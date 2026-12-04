import os
import json
import requests
import streamlit as st

from dotenv import load_dotenv
from supabase import create_client


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "llama3.2"
)

st.set_page_config(
    page_title="AI Quiz Generator",
    page_icon="📚",
    layout="wide"
)


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

DEFAULTS = {
    "logged_in": False,
    "user_id": None,
    "email": None,
    "access_token": None,
    "refresh_token": None,
    "questions": [],
    "quiz_topic": "",
    "quiz_difficulty": "Easy",
    "quiz_submitted": False,
    "quiz_saved": False,
    "score": None,
    "percentage": None,
    "answers": {}
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


def clear_quiz():
    st.session_state.questions = []
    st.session_state.quiz_topic = ""
    st.session_state.quiz_submitted = False
    st.session_state.quiz_saved = False
    st.session_state.score = None
    st.session_state.percentage = None
    st.session_state.answers = {}


def logout():
    try:
        client = get_supabase()
        client.auth.sign_out()
    except Exception:
        pass

    for key, value in DEFAULTS.items():
        st.session_state[key] = value

    st.rerun()


# --------------------------------------------------
# SUPABASE CONNECTION
# --------------------------------------------------

def get_supabase():
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError(
            "SUPABASE_URL or SUPABASE_KEY is missing in your .env file."
        )

    client = create_client(
        SUPABASE_URL,
        SUPABASE_KEY
    )

    # Restore the logged-in user's session after Streamlit reruns.
    if (
        st.session_state.logged_in
        and st.session_state.access_token
        and st.session_state.refresh_token
    ):
        session = client.auth.set_session(
            st.session_state.access_token,
            st.session_state.refresh_token
        )

        # Keep refreshed tokens if the SDK returns a session.
        if session and getattr(session, "session", None):
            current = session.session
            st.session_state.access_token = current.access_token
            st.session_state.refresh_token = current.refresh_token

    return client


# --------------------------------------------------
# REGISTER
# --------------------------------------------------

def register_user(email, password):
    client = get_supabase()

    response = client.auth.sign_up({
        "email": email,
        "password": password
    })

    if response.user is None:
        raise Exception("Registration did not return a user.")

    if response.session is None:
        return False

    st.session_state.logged_in = True
    st.session_state.user_id = response.user.id
    st.session_state.email = response.user.email
    st.session_state.access_token = response.session.access_token
    st.session_state.refresh_token = response.session.refresh_token

    return True


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

def login_user(email, password):
    client = get_supabase()

    response = client.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    if response.user is None or response.session is None:
        raise Exception("Login failed. Please check your email and password.")

    st.session_state.logged_in = True
    st.session_state.user_id = response.user.id
    st.session_state.email = response.user.email
    st.session_state.access_token = response.session.access_token
    st.session_state.refresh_token = response.session.refresh_token

    return True


# --------------------------------------------------
# GENERATE QUIZ USING OLLAMA
# --------------------------------------------------

def generate_quiz(notes, difficulty, question_count):

    prompt = f"""
You are an educational quiz generator.

Create exactly {question_count} multiple-choice questions
from the study material below.

Difficulty: {difficulty}

Return ONLY valid JSON in this format:

{{
  "questions": [
    {{
      "question": "Question text",
      "options": [
        "Option 1",
        "Option 2",
        "Option 3",
        "Option 4"
      ],
      "answer": "Correct option text",
      "explanation": "Short explanation"
    }}
  ]
}}

Rules:
- Create exactly {question_count} questions.
- Each question must have exactly four options.
- The answer must exactly match one of the four options.
- Use only the supplied study material.
- Do not include markdown or text outside the JSON.

STUDY MATERIAL:
{notes}
"""

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json"
            },
            timeout=300
        )

        response.raise_for_status()

        result = response.json()
        generated_text = result.get("response", "")

        data = json.loads(generated_text)
        questions = data.get("questions", [])

        if len(questions) != question_count:
            raise ValueError(
                f"Ollama returned {len(questions)} questions, "
                f"but {question_count} were requested. Try again."
            )

        for number, question in enumerate(questions, start=1):
            if not isinstance(question, dict):
                raise ValueError(f"Question {number} has an invalid format.")

            options = question.get("options", [])
            answer = question.get("answer", "")

            if len(options) != 4:
                raise ValueError(
                    f"Question {number} does not have four options."
                )

            if answer not in options:
                raise ValueError(
                    f"Question {number} has an invalid correct answer."
                )

            question["question"] = str(question.get("question", ""))
            question["options"] = [str(option) for option in options]
            question["answer"] = str(answer)
            question["explanation"] = str(
                question.get("explanation", "")
            )

        return questions

    except requests.exceptions.ConnectionError:
        raise Exception(
            "Cannot connect to Ollama. Open Ollama and check that it is running."
        )

    except requests.exceptions.Timeout:
        raise Exception(
            "Ollama took too long. Try fewer questions or try again."
        )

    except requests.exceptions.RequestException as error:
        raise Exception(f"Ollama connection error: {error}")

    except json.JSONDecodeError:
        raise Exception(
            "Ollama returned invalid JSON. Please generate the quiz again."
        )


# --------------------------------------------------
# SAVE QUIZ TO SUPABASE
# --------------------------------------------------

def save_quiz(
    topic,
    difficulty,
    questions,
    answers,
    score,
    percentage
):
    try:
        client = get_supabase()

        user_id = st.session_state.user_id

        if not user_id:
            raise Exception("User ID is missing. Please log in again.")

        quiz_data = {
            "user_id": user_id,
            "topic": topic,
            "difficulty": difficulty,
            "question_count": len(questions),
            "questions": questions,
            "answers": answers,
            "score": score,
            "percentage": percentage
        }

        response = (
            client
            .table("quizzes")
            .insert(quiz_data)
            .execute()
        )

        if not response.data:
            raise Exception(
                "Supabase did not confirm that the quiz was inserted."
            )

        return response.data[0]

    except Exception as error:
        raise Exception(f"Could not save quiz: {error}")


# --------------------------------------------------
# GET QUIZ HISTORY
# --------------------------------------------------

def get_quiz_history():
    client = get_supabase()

    user_id = st.session_state.user_id

    if not user_id:
        return []

    response = (
        client
        .table("quizzes")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )

    return response.data or []


# --------------------------------------------------
# LOGIN AND REGISTRATION SCREEN
# --------------------------------------------------

def authentication_screen():

    st.title("📚 AI Quiz Generator")
    st.write("Sign in or create an account to continue.")

    login_tab, signup_tab = st.tabs([
        "Login",
        "Create Account"
    ])

    with login_tab:

        st.subheader("Login")

        with st.form("login_form"):

            email = st.text_input("Email")
            password = st.text_input(
                "Password",
                type="password"
            )

            login_button = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if login_button:

            if not email or not password:
                st.warning("Enter your email and password.")

            else:
                try:
                    login_user(email.strip(), password)
                    st.success("Login successful!")
                    st.rerun()

                except Exception as error:
                    st.error(f"Login error: {error}")

    with signup_tab:

        st.subheader("Create Account")

        with st.form("signup_form"):

            new_email = st.text_input("Email address")
            new_password = st.text_input(
                "Create password",
                type="password"
            )
            confirm_password = st.text_input(
                "Confirm password",
                type="password"
            )

            signup_button = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

        if signup_button:

            if not new_email or not new_password:
                st.warning("Please complete all fields.")

            elif new_password != confirm_password:
                st.error("Passwords do not match.")

            elif len(new_password) < 6:
                st.error("Password must have at least 6 characters.")

            else:
                try:
                    logged_in = register_user(
                        new_email.strip(),
                        new_password
                    )

                    if logged_in:
                        st.success("Account created successfully!")
                        st.rerun()
                    else:
                        st.success(
                            "Account created. Please confirm your email "
                            "and then log in."
                        )

                except Exception as error:
                    st.error(f"Registration error: {error}")


# --------------------------------------------------
# QUIZ SUBMISSION
# --------------------------------------------------

def submit_quiz():

    questions = st.session_state.questions
    answers = {}

    score = 0

    for index, question in enumerate(questions):

        selected = st.session_state.get(
            f"answer_{index}"
        )

        answers[str(index)] = selected

        if selected == question["answer"]:
            score += 1

    percentage = round(
        (score / len(questions)) * 100
    )

    st.session_state.answers = answers
    st.session_state.score = score
    st.session_state.percentage = percentage
    st.session_state.quiz_submitted = True

    # Save the result immediately after submission.
    try:
        saved_record = save_quiz(
            topic=st.session_state.quiz_topic,
            difficulty=st.session_state.quiz_difficulty,
            questions=questions,
            answers=answers,
            score=score,
            percentage=percentage
        )

        st.session_state.quiz_saved = True
        st.session_state.saved_quiz_id = saved_record["id"]

    except Exception as error:
        st.session_state.quiz_saved = False
        st.session_state.save_error = str(error)


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main_app():

    st.title("📚 AI Quiz Generator")

    st.sidebar.success(
        f"Logged in as: {st.session_state.email}"
    )

    if st.sidebar.button("Logout"):
        logout()

    st.sidebar.divider()

    page = st.sidebar.radio(
        "Menu",
        ["Generate Quiz", "Quiz History"]
    )

    # ----------------------------------------------
    # GENERATE QUIZ
    # ----------------------------------------------

    if page == "Generate Quiz":

        st.header("Generate Your Quiz")

        if not st.session_state.questions:

            with st.form("generate_form"):

                topic = st.text_input(
                    "Topic",
                    placeholder="Example: Introduction to Python"
                )

                notes = st.text_area(
                    "Paste your study material",
                    height=220,
                    placeholder="Paste your study notes here..."
                )

                uploaded_file = st.file_uploader(
                    "Or upload a TXT file",
                    type=["txt"]
                )

                difficulty = st.selectbox(
                    "Difficulty",
                    ["Easy", "Medium", "Hard"]
                )

                question_count = st.slider(
                    "Number of questions",
                    min_value=3,
                    max_value=15,
                    value=5
                )

                generate_button = st.form_submit_button(
                    "Generate Quiz",
                    use_container_width=True
                )

            if generate_button:

                if uploaded_file is not None:
                    notes = uploaded_file.read().decode(
                        "utf-8",
                        errors="replace"
                    )

                if not notes.strip():
                    st.warning("Please enter or upload study material.")

                elif not topic.strip():
                    st.warning("Please enter a quiz topic.")

                else:
                    with st.spinner("Generating your quiz with Ollama..."):

                        try:
                            questions = generate_quiz(
                                notes,
                                difficulty,
                                question_count
                            )

                            st.session_state.questions = questions
                            st.session_state.quiz_topic = topic.strip()
                            st.session_state.quiz_difficulty = difficulty
                            st.session_state.quiz_submitted = False
                            st.session_state.quiz_saved = False
                            st.session_state.answers = {}

                            st.rerun()

                        except Exception as error:
                            st.error(str(error))

        # ------------------------------------------
        # DISPLAY GENERATED QUESTIONS
        # ------------------------------------------

        if st.session_state.questions:

            st.subheader(
                f"Topic: {st.session_state.quiz_topic}"
            )

            st.write(
                f"Difficulty: {st.session_state.quiz_difficulty}"
            )

            questions = st.session_state.questions

            if not st.session_state.quiz_submitted:

                with st.form("answer_form"):

                    for index, question in enumerate(questions):

                        st.markdown(
                            f"### Question {index + 1}"
                        )

                        st.write(question["question"])

                        st.radio(
                            "Choose your answer:",
                            question["options"],
                            key=f"answer_{index}",
                            index=None
                        )

                        st.divider()

                    submit_button = st.form_submit_button(
                        "Submit Answers",
                        use_container_width=True
                    )

                if submit_button:
                    submit_quiz()
                    st.rerun()

            # --------------------------------------
            # DISPLAY RESULTS
            # --------------------------------------

            else:

                st.subheader("Quiz Results")

                st.metric(
                    "Your Score",
                    f"{st.session_state.score}/{len(questions)}"
                )

                st.metric(
                    "Percentage",
                    f"{st.session_state.percentage}%"
                )

                if st.session_state.quiz_saved:
                    st.success(
                        "Your quiz result was saved successfully in Supabase!"
                    )
                else:
                    st.error(
                        "Your quiz result could not be saved."
                    )

                    st.code(
                        st.session_state.get(
                            "save_error",
                            "Unknown database error."
                        )
                    )

                    if st.button("Retry saving result"):
                        try:
                            saved_record = save_quiz(
                                topic=st.session_state.quiz_topic,
                                difficulty=st.session_state.quiz_difficulty,
                                questions=questions,
                                answers=st.session_state.answers,
                                score=st.session_state.score,
                                percentage=st.session_state.percentage
                            )

                            st.session_state.quiz_saved = True
                            st.session_state.saved_quiz_id = saved_record["id"]
                            st.success("Quiz saved successfully!")
                            st.rerun()

                        except Exception as error:
                            st.error(f"Save error: {error}")

                st.divider()
                st.subheader("Answer Review")

                for index, question in enumerate(questions):

                    selected = st.session_state.answers.get(
                        str(index)
                    )

                    st.markdown(
                        f"**Question {index + 1}:** "
                        f"{question['question']}"
                    )

                    st.write(f"Your answer: {selected or 'Not answered'}")
                    st.write(f"Correct answer: {question['answer']}")
                    st.write(f"Explanation: {question['explanation']}")

                    st.divider()

                if st.button("Generate Another Quiz"):
                    clear_quiz()
                    st.rerun()

    # ----------------------------------------------
    # QUIZ HISTORY
    # ----------------------------------------------

    elif page == "Quiz History":

        st.header("Your Quiz History")

        try:
            history = get_quiz_history()

            if not history:
                st.info("No quiz results found yet.")

            else:
                st.success(
                    f"Found {len(history)} saved quiz results."
                )

                for quiz in history:

                    with st.expander(
                        f"{quiz.get('topic', 'Quiz')} — "
                        f"{quiz.get('score', 0)}/"
                        f"{quiz.get('question_count', 0)}"
                    ):

                        st.write(
                            f"Difficulty: {quiz.get('difficulty')}"
                        )

                        st.write(
                            f"Score: {quiz.get('score')}/"
                            f"{quiz.get('question_count')}"
                        )

                        st.write(
                            f"Percentage: {quiz.get('percentage')}%"
                        )

                        st.write(
                            f"Created: {quiz.get('created_at')}"
                        )

        except Exception as error:
            st.error(f"Could not load quiz history: {error}")


# --------------------------------------------------
# APPLICATION ENTRY POINT
# --------------------------------------------------

def main():

    if not SUPABASE_URL or not SUPABASE_KEY:
        st.error(
            "Supabase settings are missing. "
            "Please check your .env file."
        )
        st.stop()

    if st.session_state.logged_in:

        try:
            main_app()

        except Exception as error:
            st.error(f"Application error: {error}")

    else:
        authentication_screen()


if __name__ == "__main__":
    main()