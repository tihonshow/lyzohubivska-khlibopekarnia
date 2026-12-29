# Лизогубівська Хлібопекарня — сайт

Одностраничный лендинг на Astro + TypeScript + Tailwind CSS v4 + GSAP. Данные каталога и все фотографии извлечены из `Каталог ЛЛ.pdf` (не удалять — исходный источник правды).

## Структура

```
Каталог ЛЛ.pdf          # оригинал клиента, не изменять/не удалять
DESIGN.md                # дизайн-документация/архитектура
scripts/                 # одноразовый конвейер извлечения данных из PDF
  extract_catalog.py      # PDF -> catalog_raw.json (сопоставление фото/названия/веса по координатам)
  build_catalog.py        # catalog_raw.json -> src/data/catalog.json (категории, слаги)
  export_images.py        # PDF -> public/images/products/**/*.webp (+ логотип), с восстановлением
                           # настоящей прозрачности (PDF SMask) и очисткой фоновых артефактов
src/
  data/catalog.json        # 132 товара / 12 категорий — единственный источник данных для сайта
  layouts/Layout.astro     # <head>, SEO, JSON-LD
  components/              # Header, Hero, Catalog, Delivery, Partnership, Contacts, Footer
  styles/global.css        # цветовые токены, шрифты, @theme (Tailwind v4)
public/images/
  products/<категорія>/    # оптимизированные WebP-фото товаров
  logo/                     # цветной логотип, белый силуэт, favicon-заготовки
```

## Команды

| Команда           | Действие                                   |
| ----------------- | ------------------------------------------- |
| `npm install`      | установка зависимостей                      |
| `npm run dev`      | локальный сервер на `localhost:4321`        |
| `npm run build`    | продакшн-сборка в `./dist/`                 |
| `npm run preview`  | предпросмотр собранного сайта               |

## Перед запуском в продакшн

1. **Домен.** В `astro.config.mjs` указан временный `site: 'https://lyzohubivska-khlibopekarnia.example'` — заменить на реальный домен (от него зависят sitemap.xml, canonical, Open Graph), и обновить `Sitemap:` в `public/robots.txt`.
2. **Доставка / Viber / контакты.** Тексты в `Delivery.astro`, `Partnership.astro`, `Contacts.astro` содержат только подтверждённые факты (без цены/сроков доставки, с реальными номерами телефонов и Viber). Если клиент предоставит условия доставки — дополнить `Delivery.astro`.
3. **Шрифты.** Оригинальный шрифт каталога Adlery Pro лицензирован как CC BY-NC (некоммерческое использование) — на сайте он заменён на **Pacifico** (аналогичный округлый почерк, полная поддержка українських літер, SIL OFL). Poppins из каталога не поддерживает кирилицю — заменён на **Montserrat**. Подробности в `DESIGN.md`.

## Пересборка данных каталога (если PDF обновится)

```sh
python scripts/extract_catalog.py     # -> scripts/catalog_raw.json
python scripts/build_catalog.py       # -> src/data/catalog.json
python scripts/export_images.py       # -> public/images/** (можно занять 10-15 минут)
python scripts/generate_thumbnails.py # -> *-thumb.webp для сетки каталогу (пара хвилин)
```

`generate_thumbnails.py` зменшує копії для карток каталогу до ~560px (картки рендеряться максимум на ~460px) — лайтбокс і надалі показує оригінал з `export_images.py` у повній роздільній здатності.

Требует Python-пакеты: `pymupdf`, `pillow`, `scipy`, `numpy`.
