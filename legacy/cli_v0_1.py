# main.py - النسخة الأولية 0.1 لنظام حجز تذاكر السينما

print("--- THE SCRIPT IS RUNNING ---")
movies = []
bookings = []

def add_movie():
    title = input("Movie title: ").strip()
    genre = input("Movie genre (e.g., Action, Drama): ").strip()
    if not title:
        print("Movie title is required.")
        return
    movies.append({"title": title, "genre": genre})
    print(f"Movie '{title}' added successfully.")

def view_movies():
    if not movies:
        print("No movies available.")
        return
    print("\nAvailable Movies:")
    for index, movie in enumerate(movies, start=1):
        print(f"{index}. {movie['title']} [{movie['genre']}]")

def add_booking():
    customer_name = input("Customer name: ").strip()
    movie_title = input("Movie title to book: ").strip()
    seats_count = input("Number of seats: ").strip()
    booking = {
        "customer": customer_name,
        "movie": movie_title,
        "seats": seats_count
    }
    bookings.append(booking)
    print("Booking added successfully.")

def view_bookings():
    if not bookings:
        print("No bookings found.")
        return
    print("\nCurrent Bookings:")
    for index, booking in enumerate(bookings, start=1):
        print(f"{index}. {booking['customer']} -> {booking['movie']} (Seats: {booking['seats']})")

def show_menu():
    print("\n=== Cinema Booking System (v0.1) ===")
    print("1. Add Movie")
    print("2. View Movies")
    print("3. Add Booking")
    print("4. View Bookings")
    print("5. Exit")

def main():
    while True:
        show_menu()
        choice = input("Choose an option: ").strip()
        if choice == "1":
            add_movie()
        elif choice == "2":
            view_movies()
        elif choice == "3":
            add_booking()
        elif choice == "4":
            view_bookings()
        elif choice == "5":
            print("Goodbye!")
            break
        else:
            print("Invalid option. Try again.")

if __name__ == "__main__":
    main()