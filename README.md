# Chart Engine

A local web app that turns plain-English descriptions into publication-quality charts.

Describe what you want to show. The app generates a styled chart using Claude. Then tweak it with sliders, color pickers, and direct text edits without re-running the model. For big changes, ask Claude again.

Built for researchers and writers who want Economist-style charts from their own data, fast.

## What it does

- Point it at a folder of CSV files on your computer
- Describe your chart in plain English ("How did loan complexity change between 2012 and 2017?")
- Claude generates a fully styled Plotly chart: finding-first title, inline labels, annotated data points, source line
- Tweak title, font size, colors, and margins with controls on the right panel, no LLM call needed
- Drag annotations to reposition them, positions persist on refresh
- Save multiple charts, switch between them, undo and redo changes
- Export to PNG

## Stack

- Python / Flask (backend)
- Plotly.js (chart rendering)
- Claude API via `anthropic` SDK (chart generation)
- Vanilla JS, no build step

## Setup

1. Clone the repo
2. Install dependencies:
   ```
   pip install flask anthropic pandas python-dotenv
   ```
3. Create a `.env` file in the project root:
   ```
   ANTHROPIC_API_KEY=your_key_here
   ```
4. Run the server:
   ```
   python3 app.py
   ```
5. Open `http://localhost:5001`

## Usage

1. Enter the path to a folder of CSV files and click Load (or use the folder browse button)
2. Select a file from the list
3. Type what you want to see in the prompt bar and press Enter
4. Use the right panel to adjust the chart without re-generating
5. Use "Ask Claude to change" for bigger edits

## Notes

- Data stays on your machine. Only a statistical summary of your CSV is sent to the Claude API, not the raw file.
- The house style is defined in `house_style.py`. Edit the system prompt there to change the visual defaults.
- The folder browse button requires macOS.
