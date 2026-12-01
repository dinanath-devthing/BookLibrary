import os

from dotenv import load_dotenv
from google import genai

from utils.config import (
    LIBRARY_DATA,
    SYSTEM_PROMPT,
    get_recommendations,
    manage_reading_list,
    search_books,
    track_reading,
)
from utils.parser import parse_array_parameter, parse_function_call


load_dotenv()


VALID_GENRES = (
    "fiction",
    "non_fiction",
    "mystery",
    "romance",
    "sci_fi",
    "biography",
    "history",
)
VALID_ACTIONS = ("add", "remove", "view")
VALID_STATUSES = ("reading", "completed", "paused", "abandoned")


def _bounded_integer(parameters, name, default, minimum, maximum):
    value = parameters.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def _format_book(book, include_id=False):
    genre = book["genre"].replace("_", " ").title()
    lines = [
        f"{book['title']} by {book['author']}",
        f"Genre: {genre}, Pages: {book['pages']}, Rating: {book['rating']}/5",
    ]
    if include_id and "book_id" in book:
        lines.append(f"ID: {book['book_id']}")
    return "\n".join(lines)


class LibraryAssistant:
    def __init__(self, api_key=None):
        self.api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY")
        if not self.api_key or not self.api_key.strip():
            raise ValueError("GEMINI_API_KEY not found in environment variables.")

        self.api_key = self.api_key.strip()
        self.client = genai.Client(api_key=self.api_key)
        self.model = "gemini-2.5-flash"

    def handle_function_call(self, function_name, parameters):
        """Validate and execute one parsed library operation."""
        if not isinstance(parameters, dict):
            raise ValueError("Function parameters must be provided as a mapping")

        if function_name == "search_books":
            query = parameters.get("query")
            if not isinstance(query, str) or not query.strip():
                return "Search query is required"
            genre = parameters.get("genre")
            if genre is not None and genre not in VALID_GENRES:
                return "Invalid genre. Valid genres: " + ", ".join(VALID_GENRES)
            try:
                max_results = _bounded_integer(parameters, "max_results", 10, 1, 20)
            except ValueError as error:
                return str(error)
            result = search_books(query.strip(), genre, max_results)
            books = result["books"]
            if not books:
                return "No books found."
            return f"Found {result['count']} book(s):\n\n" + "\n\n".join(
                _format_book(book, include_id=True) for book in books
            )

        if function_name == "manage_reading_list":
            action = parameters.get("action")
            if action not in VALID_ACTIONS:
                return "Invalid action. Valid actions: " + ", ".join(VALID_ACTIONS)
            if action == "view":
                result = manage_reading_list(action)
                if not result["books"]:
                    return "Your reading list is empty."
                return (
                    f"Your reading list ({result['count']} book(s)):\n\n"
                    + "\n\n".join(_format_book(book) for book in result["books"])
                )

            book_id = parameters.get("book_id")
            book_title = parameters.get("book_title")
            if not (
                isinstance(book_id, str) and book_id.strip()
                or isinstance(book_title, str) and book_title.strip()
            ):
                return f"Book ID or title required for {action} action"
            result = manage_reading_list(
                action,
                book_id.strip() if isinstance(book_id, str) and book_id.strip() else None,
                book_title.strip() if isinstance(book_title, str) and book_title.strip() else None,
            )
            return result["message"]

        if function_name == "get_recommendations":
            if "genres" not in parameters:
                return "At least one genre is required for recommendations"
            genres = parse_array_parameter(parameters["genres"])
            if not genres:
                return "At least one genre is required for recommendations"
            invalid_genres = [genre for genre in genres if genre not in VALID_GENRES]
            if invalid_genres:
                return "Invalid genres: " + ", ".join(invalid_genres)

            favorite_authors = parameters.get("favorite_authors")
            if favorite_authors is not None:
                favorite_authors = parse_array_parameter(favorite_authors)
            try:
                count = _bounded_integer(parameters, "count", 5, 1, 10)
            except ValueError as error:
                return str(error)
            result = get_recommendations(genres, favorite_authors, count)
            if not result["recommendations"]:
                return "No recommendations found for those preferences."
            return (
                f"Book recommendations ({result['count']}):\n\n"
                + "\n\n".join(_format_book(book, include_id=True) for book in result["recommendations"])
            )

        if function_name == "track_reading":
            book_id = parameters.get("book_id")
            if not isinstance(book_id, str) or not book_id.strip():
                return "Book ID is required for tracking"
            status = parameters.get("status")
            if not status:
                return "Reading status is required"
            if status not in VALID_STATUSES:
                return "Invalid status. Valid statuses: " + ", ".join(VALID_STATUSES)

            pages_read = parameters.get("pages_read")
            if pages_read is not None:
                if isinstance(pages_read, bool) or not isinstance(pages_read, int) or pages_read < 0:
                    return "pages_read must be a non-negative integer"
                book = LIBRARY_DATA["books"].get(book_id.strip())
                if book and pages_read > book["pages"]:
                    return f"pages_read cannot exceed the book's total pages ({book['pages']})"

            rating = parameters.get("rating")
            if rating is not None:
                if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
                    return "Rating must be between 1 and 5 stars"
                if status != "completed":
                    return "Rating can only be provided when status is completed"

            result = track_reading(book_id.strip(), status, pages_read, rating)
            return result["message"]

        return f"Unknown function: {function_name}"

    def chat(self, user_input):
        """Send a user query to Gemini and execute a returned library operation."""
        try:
            fullprompt = f"{SYSTEM_PROMPT}\n\nUser: {user_input}\n\nAssistant:"
            response = self.client.models.generate_content(
                model=self.model,
                contents=fullprompt,
            )
            response_text = response.text if response is not None else None
            if not isinstance(response_text, str) or not response_text.strip():
                return "I didn't receive a valid response. Please try again."

            function_name, parameters = parse_function_call(response_text)
            if function_name is not None:
                return self.handle_function_call(function_name, parameters)
            return response_text.strip()
        except Exception as error:
            return f"Sorry, I encountered an error: {error}"


def answer_library_query(query, assistant=None):
    """Convenient wrapper function for library queries."""
    try:
        if assistant is None:
            assistant = LibraryAssistant()
        return assistant.chat(query)
    except Exception as error:
        return f"Sorry, I encountered an error: {error}"


def main():
    """Run a short interactive demonstration of the library assistant."""
    print("Book Library Assistant - Intermediate Function Calling")
    print("Type 'quit' to exit")
    print("=" * 55)

    try:
        assistant = LibraryAssistant()
    except Exception as error:
        print(f"Sorry, I encountered an error: {error}")
        return

    while True:
        query = input("\nYou: ").strip()
        if query.lower() in ("quit", "exit"):
            break
        if query:
            print(f"Library: {answer_library_query(query, assistant)}")


if __name__ == "__main__":
    main()
