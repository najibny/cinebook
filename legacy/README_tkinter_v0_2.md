# Cinema Booking System
Educational project for the Software Engineering course.

## Version
0.2 - Modern GUI Prototype (CustomTkinter)

## Current Features
- Add movie (with validation: required title, no duplicates)
- View movies
- Add booking (movie chosen from list, seats validated 1-10)
- View bookings (with summary)

## Project Structure
```
main.py            # App window, sidebar, navigation
data_store.py      # In-memory data + validation rules (no UI code)
ui/theme.py        # Colors and fonts
ui/base_view.py    # Shared base class for all views
ui/*_view.py       # One file per feature
legacy/cli_v0_1.py # Original console prototype (v0.1)
```

## Install & Run
```
pip install -r requirements.txt
python main.py
```

## Notes
Data is stored in memory only and will be lost on exit.
