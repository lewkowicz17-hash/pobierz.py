# Pobiera aktualne produkty ze stopk-jet.pl do CSV. Użycie: python3 pobierz.py [limit]
import csv, html, json, re, sys, time, urllib.request

BASE = 'https://stopk-jet.pl'
# kolejność ma znaczenie: produkt dostaje pierwszą kategorię, w której się pojawi
MENUS = [('mercedes-166','Mercedes'),('porsche-170','Porsche'),('saab-174','Saab'),('audi-178','Audi'),
 ('volkswagen-153','Volkswagen'),('ford-182','Ford'),('volvo-186','Volvo'),('peugeot-190','Peugeot'),
 ('kompletne-wtryski-152','Kompletne wtryski'),('komputery-151','Komputery'),('trigger-156','Trigger'),
 ('czujniki-157','Czujniki'),('wiazki-elektryczne-158','Wiązki elektryczne'),('tps-159','TPS'),
 ('akcesoria-160','Akcesoria'),('podzespoly-155','Podzespoły'),('listwy-paliwowe-161','Listwy paliwowe'),
 ('wtryskiwacze-162','Wtryskiwacze'),('druki-3d-163','Druki 3D'),('czesci-uzywane-164','Części używane'),
 ('forte-165','Forte')]

# dopiski do nazw, których nie ma w sklepie (numer produktu z końca linku)
SUFFIX = {'242': ' Zrób to sam', '281': ' + moduł sondy AFR', '271': ' + flansza pod przepustnicę i uszczelki'}

def fix_name(name, url):
    add = SUFFIX.get(re.sub(r'.*-(\d+)\.html$', r'\1', url), '')
    return name if add.strip() in name else name.strip() + add

def get(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 StopkJetKatalog', 'Accept-Language': 'pl'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            error = e
            time.sleep(5 * (attempt + 1))
    raise error

def text(fragment):
    s = re.sub(r'(?is)<(script|style).*?</\1>', '', fragment or '')
    s = re.sub(r'(?i)<br\s*/?>|</(p|li|h\d|div|tr)>', '\n', s)
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    s = re.sub(r'[ \t\r\xa0]+', ' ', s)
    return re.sub(r'\s*\n\s*', '\n', s).strip()

def block(page, ident):
    """Zawartość elementu o danym id, razem z zagnieżdżonymi."""
    m = re.search(r'<(div|section)\b[^>]*\bid="%s"[^>]*>' % ident, page)
    if not m: return ''
    depth = 1
    for t in re.finditer(r'<(/?)%s\b' % m.group(1), page[m.end():]):
        depth += -1 if t.group(1) else 1
        if not depth: return page[m.end():m.end() + t.start()]
    return ''

def product_data(page):
    for raw in re.findall(r'(?is)<script[^>]*ld\+json[^>]*>(.*?)</script>', page):
        try: data = json.loads(raw, strict=False)
        except ValueError: continue
        items = data if isinstance(data, list) else data.get('@graph', [data])
        for d in items:
            if d.get('@type') == 'Product' or 'offers' in d: return d
    return {}

def parse(page):
    d = product_data(page)
    offer = d.get('offers') or {}
    if isinstance(offer, list): offer = offer[0]
    meta = lambda n: html.unescape((re.findall(r'<meta[^>]*property="%s"[^>]*content="([^"]*)"' % n, page) or [''])[0])
    name = html.unescape(d.get('name') or meta('og:title'))
    if offer.get('priceCurrency') != 'PLN': raise ValueError('brak ceny w PLN')
    price = float(offer['price'])
    desc = text(block(page, 'projector_longdescription')) or text(d.get('description') or '')
    image = d.get('image') or meta('og:image')
    if isinstance(image, list): image = image[0]
    if not name or price <= 0: raise ValueError('brak nazwy lub ceny')
    return name, price, desc, image

def links():
    found = {}
    for menu, category in MENUS:
        seen = set()
        for n in range(30):
            page = get(f'{BASE}/pl/menu/{menu}.html' + (f'?counter={n}' if n else ''))
            new = set(re.findall(r'href="(?:https://stopk-jet\.pl)?(/pl/products/[^"?#]+\.html)', page)) - seen
            if not new: break
            seen |= new
            for path in sorted(new): found.setdefault(BASE + path, category)
            time.sleep(1)
        print(f'{category}: {len(seen)}')
    return found

def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    found = links()
    print('Razem produktów:', len(found))
    todo = list(found.items())[:limit or None]
    rows, bad, no_desc = [], [], 0
    for url, category in todo:
        try:
            name, price, desc, image = parse(get(url))
            no_desc += not desc
            rows.append([fix_name(name, url), category, f'{price:.2f}', desc, image, url])
        except Exception as e:
            bad.append(f'{url} -> {e}')
        time.sleep(1)
    print(f'Odczytane: {len(rows)}, błędy: {len(bad)}, bez opisu: {no_desc}')
    print('\n'.join(bad))
    # nie nadpisuj dobrego pliku niepełnym
    if not rows or (not limit and bad):
        sys.exit('PRZERWANO: plik produkty.csv nie został zmieniony.')
    out = 'produkty_test.csv' if limit else 'produkty.csv'
    with open(out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(['nazwa', 'kategoria', 'cena_pln', 'opis', 'zdjecie', 'link'])
        w.writerows(rows)
    print('Zapisano', out)

if __name__ == '__main__': main()
