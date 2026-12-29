# 20 real films: implementation report

**Artwork status: 0 of 20 posters and 0 of 20 backdrops are in the project.** The image sites were blocked where this work was done.
Run `get_artwork.bat` (or `python -m scripts.fetch_artwork`) once to download them; see the README.

| # | English title (year) | Arabic title |
|---|---|---|
| 1 | The Shawshank Redemption (1994) | الخلاص من شاوشانك |
| 2 | The Godfather (1972) | العراب |
| 3 | The Dark Knight (2008) | فارس الظلام |
| 4 | Interstellar (2014) | بين النجوم |
| 5 | Titanic (1997) | تيتانيك |
| 6 | Avatar (2009) | أفاتار |
| 7 | Jurassic Park (1993) | الحديقة الجوراسية |
| 8 | The Matrix (1999) | الماتريكس |
| 9 | Gladiator (2000) | المصارع |
| 10 | Parasite (2019) | طفيلي |
| 11 | Coco (2017) | كوكو |
| 12 | Inside Out (2015) | قلباً وقالباً |
| 13 | Finding Nemo (2003) | البحث عن نيمو |
| 14 | The Lion King (1994) | الأسد الملك |
| 15 | Home Alone (1990) | وحدي في المنزل |
| 16 | The Mask (1994) | القناع |
| 17 | La La Land (2016) | لا لا لاند |
| 18 | The Notebook (2004) | دفتر الملاحظات |
| 19 | A Quiet Place (2018) | مكان هادئ |
| 20 | Knives Out (2019) | سكاكين مسلولة |

## Database changes
- 20 rows inserted into `movies` (32 in total). New nullable columns: release_year, director_ar, cast_names_ar.
- The v58 upgrade that the application performs on first start also ran: archived_at column, snacks tables with the 4 default items.
- All original rows in movies, cinema_rooms, showtimes, bookings and reserved_seats are unchanged (compared row by row).
- Backup of the database before the change: `data/backups/cinebook_before_upgrade_*.db`.

## Sources and limits
- TMDB ids, years and runtimes: 15 films checked against a TMDB 5000 data export; Parasite, Coco, La La Land, A Quiet Place and Knives Out checked by web search.
- Directors, main cast, US age ratings, Arabic titles and names were written from general knowledge, not retrieved. Please review them; Arabic titles can differ between distributors (notably Knives Out).
- Synopses are original English text with Arabic translations.
- The downloader rejects a TMDB id whose title or year does not match.
- If you edit a director or cast in Administration, the Arabic name keeps its old value.
- The new films have no showtimes; add them in Administration when you want them bookable.
- TMDB attribution: this product uses the TMDB API but is not endorsed or certified by TMDB. The artwork belongs to its owners.
