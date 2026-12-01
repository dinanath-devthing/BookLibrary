# Book Library Assistant

A command-line book library assistant powered by Google's Gemini API. It can
search a small sample catalog, manage an in-memory reading list, recommend
books by genre, and track reading progress.

## Requirements

- Python 3.9 or newer
- A Google Gemini API key

## Setup on Windows

Open PowerShell in the project directory and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root and add your API key:

```text
GEMINI_API_KEY=your_gemini_api_key
```

Keep `.env` private; it is excluded from Git by `.gitignore`.

## Run

```powershell
python main.py
```

Ask questions in the terminal, such as:

- `Find books by Agatha Christie`
- `Recommend mystery and sci-fi books`
- `Show my reading list`
- `I am halfway through B004, at page 300`

Type `quit` or `exit` to stop the assistant.

## Notes

The sample book catalog, reading list, and progress are stored in memory and
reset when the program exits. The assistant uses the `gemini-2.5-flash` model.
