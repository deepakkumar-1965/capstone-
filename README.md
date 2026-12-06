<img width="1870" height="907" alt="Screenshot 2026-12-04 154633" src="https://github.com/user-attachments/assets/22511f34-2e15-4aae-9626-01276f86a4b7" />
# AI Quiz Generator using Python, Ollama and Supabase

## Project Description

The AI Quiz Generator is a Python-based web application that automatically creates multiple-choice quizzes from study materials using AI.

It uses Ollama with the Llama 3.2 model for local AI quiz generation and Supabase for user authentication and quiz data storage.

## Technologies Used

- Python
- Streamlit
- Ollama
- Llama 3.2
- Supabase
- PostgreSQL

## Features

- User registration and login.
- AI-based quiz generation.
- Easy, Medium and Hard difficulty levels.
- Generate 3–15 multiple-choice questions.
- Four answer options per question.
- Automatic score calculation.
- Correct answers and explanations.
- Save quiz results in Supabase.
- View individual quiz history.
- Paste study materials or upload TXT files.
- Local AI generation without paid OpenAI API credits.

## Project Structure

```text
Quiz_Generated_AI_Streamlit_Login/
│
├── streamlit_app_fixed.py
├── requirements.txt
├── .env
├── .env.example
├── README.md
└── data/
```

## Requirements

Install:

1. Python 3.10 or later
2. Visual Studio Code
3. Ollama
4. Supabase account

## Ollama Setup

Install Ollama from:

https://ollama.com/download

Download the model:

```powershell
ollama pull llama3.2
```

Check installation:

```powershell
ollama list
```

## Supabase Setup

1. Create a Supabase project.
2. Copy the Project URL and Publishable API Key.
3. Create a table named `quizzes`.
4. Configure Row Level Security (RLS).
5. Create policies allowing authenticated users to insert and view their own quiz records.
6. Enable Email Authentication.

## Environment Configuration

Create a `.env` file:

```env
SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
SUPABASE_KEY=YOUR_SUPABASE_PUBLISHABLE_KEY

OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
```

Never share your secret or service-role key.

## Install Dependencies

```powershell
pip install -r requirements.txt
```

## Run the Application

Open PowerShell in the project folder and execute:

```powershell
python -m streamlit run streamlit_app_fixed.py
```

Open the application:

http://localhost:8501

## How It Works

1. Users register or log in using Supabase Authentication.
2. Users enter study material.
3. Ollama generates multiple-choice questions.
4. Users answer the generated questions.
5. The application calculates the score.
6. Quiz results are saved in the Supabase `quizzes` table.
7. Users can view their previous quiz history.

## Database

The Supabase `quizzes` table stores:

- Quiz ID
- User ID
- Topic
- Difficulty
- Question count
- Questions
- Submitted answers
- Score
- Percentage
- Creation date

Supabase Row Level Security ensures users can access only their own quiz records.
<img width="1870" height="907" alt="Screenshot 2026-12-04 154633" src="https://github.com/user-attachments/assets/5a135662-ea43-465b-bf4a-0a775bdb0664" />

## Conclusion

This project provides an AI-powered learning platform using Python, Streamlit, Ollama and Supabase. It helps students create practice quizzes, evaluate their knowledge and maintain their quiz history using locally generated AI questions.
