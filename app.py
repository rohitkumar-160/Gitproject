import os
import requests
import re
import numpy as np
import base64
import string

from sklearn.metrics.pairwise import cosine_similarity
from flask import Flask, request, jsonify, send_from_directory
from sklearn.feature_extraction.text import TfidfVectorizer
import builtins
from flask_cors import CORS

# === CONFIG ===
GITHUB_OWNER = os.getenv("GITHUB_OWNER", "Rohit-Kumar80")
GITHUB_REPO = os.getenv("GITHUB_REPO", "git-demo-project")
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main")
IBM_GITHUB_TOKEN = os.getenv("IBM_GITHUB_TOKEN", "")

WATSONX_DEPLOYMENT_ID = os.getenv("WATSONX_DEPLOYMENT_ID", "42970090-c996-4993-b486-b6eedc1a54d7")
WATSONX_REGION = os.getenv("WATSONX_REGION", "jp-tok")
WATSONX_API_KEY = os.getenv("WATSONX_API_KEY", "")
WATSONX_ENDPOINT_TYPE = os.getenv("WATSONX_ENDPOINT_TYPE", "public")  # "public" or "private"

app = Flask(__name__, static_url_path='/static', static_folder='frontend')
CORS(app)

def get_watsonx_base_url():
    if WATSONX_ENDPOINT_TYPE == "private":
        return f"https://private.{WATSONX_REGION}.ml.cloud.ibm.com"
    else:
        return f"https://{WATSONX_REGION}.ml.cloud.ibm.com"

def get_watsonx_access_token():
    token_response = requests.post(
        'https://iam.cloud.ibm.com/identity/token',
        data={
            "apikey": WATSONX_API_KEY,
            "grant_type": 'urn:ibm:params:oauth:grant-type:apikey'
        }
    )
    if token_response.status_code != 200:
        raise Exception(f"Authentication failed: {token_response.status_code}")
    return token_response.json()["access_token"]

def list_markdown_files(owner, repo, branch="main"):
    api_url = f"https://api.github.ibm.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    headers = {"Authorization": f"token {IBM_GITHUB_TOKEN}"}
    res = requests.get(api_url, headers=headers)
    paths = []
    if res.status_code == 200:
        for file in res.json().get("tree", []):
            if file["path"].endswith(".md"):
                paths.append(file["path"])
    return paths

def fetch_markdown_files(owner, repo, file_paths, branch="main"):
    base_url = f"https://raw.github.ibm.com/{owner}/{repo}/{branch}/"
    headers = {"Authorization": f"token {IBM_GITHUB_TOKEN}"}
    all_text = ""
    for path in file_paths:
        url = base_url + path
        res = requests.get(url, headers=headers)
        if res.status_code == 200:
            all_text += f"\n\n# File: {path}\n" + res.text
    return all_text

def preprocess(text, chunk_size=300):
    text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
    text = re.sub(r'#.*', '', text)
    words = text.split()
    return [' '.join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)] if words else ["No content available"]

def embed_chunks(chunks):
    vectorizer = TfidfVectorizer().fit(chunks)
    vectors = vectorizer.transform(chunks).toarray()
    return vectors, vectorizer

def embed_text(text, vectorizer):
    return vectorizer.transform([text]).toarray()[0]

def find_best_chunk(user_question, chunks, chunk_vectors, vectorizer):
    q_vector = embed_text(user_question, vectorizer)
    scores = cosine_similarity([q_vector], chunk_vectors)[0]
    best_idx = int(np.argmax(scores))
    if scores[best_idx] < 0.5:
        question_words = set(user_question.lower().split())
        for idx, chunk in enumerate(chunks):
            if question_words.intersection(set(chunk.lower().split())):
                return chunk, scores[idx]
    return chunks[best_idx], float(scores[best_idx])

def generate_answer_locally(context, question):
    sentences = re.split(r'[.!?]', context)
    sentences = [s.strip() for s in sentences if s.strip()]
    question_words = set(question.lower().split())
    relevant_sentences = []
    for sentence in sentences:
        sentence_words = set(sentence.lower().split())
        if question_words.intersection(sentence_words):
            relevant_sentences.append(sentence)
    if not relevant_sentences:
        return None
    answer_text = ". ".join(relevant_sentences[:3])
    return answer_text

builtins.generate_answer_locally = generate_answer_locally

def generate_answer_watsonx(question):
    try:
        access_token = get_watsonx_access_token()
        base_url = get_watsonx_base_url()
        deployment_id = WATSONX_DEPLOYMENT_ID
        ai_service_url = f"{base_url}/ml/v4/deployments/{deployment_id}/ai_service?version=2021-05-01"
        prompt = (
            "Answer the following question accurately and concisely using your general knowledge. "
            "If you do not have information about the question, reply with: 'There is no information about it.'\n\n"
            f"Question: {question}\n\nAnswer:"
        )
        payload = {
            "messages": [
                {
                    "content": prompt,
                    "role": "user"
                }
            ]
        }
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + access_token,
            'Accept': 'application/json'
        }
        response = requests.post(ai_service_url, json=payload, headers=headers)
        if response.status_code == 200:
            result = response.json()
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0].get('message', {}).get('content', '')
                if content:
                    return content.strip()
            elif 'results' in result and len(result['results']) > 0:
                generated_text = result['results'][0].get('generated_text', '')
                if generated_text:
                    return generated_text.strip()
            elif 'generated_text' in result:
                return result['generated_text'].strip()
            elif 'output' in result:
                return result['output'].strip()
            else:
                return str(result).strip()
        else:
            raise Exception(f"WatsonX API failed with status {response.status_code}: {response.text}")
    except Exception as e:
        return f"Error: Could not generate answer. {str(e)}"

def fetch_qa_database():
    qa_path = create_qa_file_if_not_exists()
    base_url = f"https://raw.github.ibm.com/{GITHUB_OWNER}/{GITHUB_REPO}/{GITHUB_BRANCH}/{qa_path}"
    headers = {"Authorization": f"token {IBM_GITHUB_TOKEN}"}
    res = requests.get(base_url, headers=headers)
    qa_pairs = []
    if res.status_code == 200:
        content = res.text
        qas = content.split('---')
        for qa in qas:
            q_match = re.search(r'## Question\s+(.*?)\s+## Answer', qa, re.DOTALL)
            a_match = re.search(r'## Answer\s+(.*)', qa, re.DOTALL)
            if q_match and a_match:
                question = q_match.group(1).strip()
                answer = a_match.group(1).strip()
                qa_pairs.append((question, answer))
    return qa_pairs

def normalize_text(text):
    return text.lower().translate(str.maketrans('', '', string.punctuation)).strip()

def extract_main_topics(text):
    """
    Extracts main topics/frameworks from the question.
    You can expand this list as needed.
    """
    topics = [
        "springboot", "spring boot", "swing", "java swing", "javafx", "flask", "django", "react", "angular", "vue",
        "express", "nodejs", "node.js", "dotnet", ".net", "kotlin", "scala", "typescript", "javascript", "python",
        "java", "c++", "c#", "ruby", "rails", "go", "rust"
    ]
    text = text.lower()
    found = []
    for topic in topics:
        if topic in text:
            found.append(topic)
    return found

def extract_main_phrases(text):
    """
    Extracts all possible n-grams (phrases) from the question, from longest to shortest.
    """
    words = text.lower().split()
    ngrams = []
    for n in range(len(words), 0, -1):
        for i in range(len(words) - n + 1):
            ngram = ' '.join(words[i:i+n])
            ngrams.append(ngram)
    return ngrams

def find_answer_in_chunks(user_question, chunks):
    # Normalize the question and get all words (no stopword filtering)
    normalized_question = normalize_text(user_question)
    question_words = set(normalized_question.split())
    matches = []
    for chunk in chunks:
        # Split chunk into lines for more granular search
        lines = chunk.split('\n')
        for line in lines:
            normalized_line = normalize_text(line)
            line_words = set(normalized_line.split())
            # If ANY question word is present in the line, add it
            if question_words & line_words:
                matches.append(line.strip())
    if matches:
        # Return up to 3 matching lines as the answer
        return ". ".join(matches[:3])
    return "I don't have an answer for that."

def find_answer_in_qa_database(user_question):
    qa_pairs = fetch_qa_database()
    user_question_lower = user_question.strip().lower()
    user_question_normalized = re.sub(r'[^\w\s]', '', user_question_lower)
    user_words = user_question_normalized.split()

    # 1. Try to match the longest phrase in the user's question to a Q&A question (2+ words)
    main_phrases = extract_main_phrases(user_question_normalized)
    for phrase in main_phrases:
        if len(phrase.split()) > 1:  # Only consider phrases of 2+ words
            for q, a in qa_pairs:
                q_normalized = re.sub(r'[^\w\s]', '', q.strip().lower())
                if phrase in q_normalized:
                    return a
            # If a multi-word phrase is present but not found, try the last word only
            last_word = phrase.split()[-1]
            for q, a in qa_pairs:
                q_normalized = re.sub(r'[^\w\s]', '', q.strip().lower())
                # Only match if the Q&A question contains the last word as a separate word
                if re.search(r'\b' + re.escape(last_word) + r'\b', q_normalized):
                    return a
            # If neither found, do not fallback to more general answers
            return "I don't have an answer for that."

    # 2. If only single-word question, try to match that word
    if len(user_words) == 1:
        word = user_words[0]
        for q, a in qa_pairs:
            q_normalized = re.sub(r'[^\w\s]', '', q.strip().lower())
            if re.search(r'\b' + re.escape(word) + r'\b', q_normalized):
                return a

    # 3. No answer found
    return "I don't have an answer for that."

def create_qa_file_if_not_exists():
    qa_paths = [p for p in list_markdown_files(GITHUB_OWNER, GITHUB_REPO, GITHUB_BRANCH) if p == "qa_database.md"]
    if not qa_paths:
        create_qa_file()
        return "qa_database.md"
    return qa_paths[0]

def create_qa_file():
    content = "# Q&A Database\n\nThis file contains questions and answers added through user feedback.\n\n"
    api_url = f"https://api.github.ibm.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/contents/qa_database.md"
    headers = {
        "Authorization": f"token {IBM_GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    data = {
        "message": "Create Q&A database",
        "content": base64.b64encode(content.encode()).decode(),
        "branch": GITHUB_BRANCH
    }
    response = requests.put(api_url, headers=headers, json=data)
    return {"success": response.status_code == 201}

def store_qa_in_github(question, answer):
    try:
        qa_path = create_qa_file_if_not_exists()
        api_url = f"https://api.github.ibm.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/contents/{qa_path}"
        headers = {
            "Authorization": f"token {IBM_GITHUB_TOKEN}",
            "Accept": "application/vnd.github.v3+json"
        }
        response = requests.get(api_url, headers=headers)
        if response.status_code != 200:
            return {"success": False, "reason": "Failed to get file"}
        file_data = response.json()
        current_content = base64.b64decode(file_data["content"]).decode()
        sha = file_data["sha"]
        new_qa = f"\n## Question\n\n{question}\n\n## Answer\n\n{answer}\n\n---\n"
        updated_content = current_content + new_qa
        update_data = {
            "message": f"Add new Q&A: {question[:30]}...",
            "content": base64.b64encode(updated_content.encode()).decode(),
            "sha": sha,
            "branch": GITHUB_BRANCH
        }
        update_response = requests.put(api_url, headers=headers, json=update_data)
        success = update_response.status_code == 200
        if success:
            return {"success": True}
        else:
            return {"success": False, "reason": f"Failed to update file: {update_response.status_code}"}
    except Exception as e:
        return {"success": False, "reason": str(e)}

def refresh_knowledge_base():
    global md_paths, all_text, chunks, chunk_vectors, vectorizer
    md_paths = list_markdown_files(GITHUB_OWNER, GITHUB_REPO, GITHUB_BRANCH)
    all_text = fetch_markdown_files(GITHUB_OWNER, GITHUB_REPO, md_paths, GITHUB_BRANCH)
    chunks = preprocess(all_text)
    if len(chunks) == 0 or chunks == ["No content available"]:
        chunk_vectors, vectorizer = None, None
    else:
        chunk_vectors, vectorizer = embed_chunks(chunks)

def refresh_qa_database_only():
    global chunks, chunk_vectors, vectorizer
    qa_path = create_qa_file_if_not_exists()
    qa_text = fetch_markdown_files(GITHUB_OWNER, GITHUB_REPO, [qa_path], GITHUB_BRANCH)
    qa_chunks = preprocess(qa_text)
    if len(qa_chunks) == 0 or qa_chunks == ["No content available"]:
        chunk_vectors, vectorizer = None, None
    else:
        chunk_vectors, vectorizer = embed_chunks(qa_chunks)

print("Fetching and embedding all markdown files...")
md_paths = list_markdown_files(GITHUB_OWNER, GITHUB_REPO, GITHUB_BRANCH)
all_text = fetch_markdown_files(GITHUB_OWNER, GITHUB_REPO, md_paths, GITHUB_BRANCH)
chunks = preprocess(all_text)
if len(chunks) == 0 or chunks == ["No content available"]:
    chunk_vectors, vectorizer = None, None
else:
    chunk_vectors, vectorizer = embed_chunks(chunks)
print("Ready.")
print("Chunks preview:", chunks[:3])
print("All questions in Q&A DB:", [q for q, _ in fetch_qa_database()])

print("Markdown files found:", md_paths)
print("First 3 chunks:", chunks[:3])

# Test chunk search for a sample question
test_question = "what is wsgi"
test_chunk_answer = find_answer_in_chunks(test_question, chunks)
print(f"Chunk search result for '{test_question}':", test_chunk_answer)

@app.route("/")
def index():
    return send_from_directory('frontend', 'index.html')

@app.route("/static/<path:filename>")
def serve_static(filename):
    return send_from_directory('frontend', filename)

@app.route("/ask", methods=["POST"])
def ask():
    print("ASK ENDPOINT CALLED")
    user_question = request.json.get("question", "")
    print(f"Received question: '{user_question}'")
    if not user_question:
        return jsonify({"error": "No question provided"}), 400

    answer_from_qa = find_answer_in_qa_database(user_question)
    if answer_from_qa:
        return jsonify({
            "answer": answer_from_qa,
            "low_confidence": False,
            "from_database": True
        })

    if chunks and chunk_vectors is not None and vectorizer is not None:
        answer_from_chunks = find_answer_in_chunks(user_question, chunks)
        if answer_from_chunks:
            return jsonify({
                "answer": answer_from_chunks,
                "low_confidence": False,
                "from_local": True
            })

    # If not found in repo or Q&A DB
    return jsonify({
        "answer": "There is no information about it in my repo.",
        "low_confidence": True,
        "from_ai": False,
        "options": ["provide_answer", "ask_ai"]
    })

@app.route("/generate-answer", methods=["POST"])
def generate_foundation_model_answer():
    question = request.json.get("question", "")
    if not question:
        return jsonify({"error": "No question provided"}), 400
    try:
        answer = generate_answer_watsonx(question)
        if answer and not answer.lower().startswith("error:"):
            return jsonify({"answer": answer})
        else:
            return jsonify({
                "answer": "Sorry, I couldn't generate an answer right now. There might be an issue with the WatsonX connection.",
                "error": answer
            })
    except Exception as e:
        return jsonify({
            "answer": f"Sorry, I couldn't generate an answer right now. There might be an issue with the WatsonX connection. Error: {str(e)[:100]}",
            "error": str(e)
        })

@app.route("/submit-feedback", methods=["POST"])
def submit_feedback():
    question = request.json.get("question", "")
    answer = request.json.get("answer", "")
    source = request.json.get("source", "user")
    if not question or not answer:
        return jsonify({"error": "Question and answer are required"}), 400
    if source == "ai":
        answer = answer  # No extra line for AI answers
    else:
        answer = f"{answer}\n\n*This answer was contributed by a user.*"
    result = store_qa_in_github(question, answer)
    if result.get("success", False):
        refresh_qa_database_only()  # Only refresh Q&A DB, not all markdown files
        return jsonify({"message": "Answer is saved successfully."})
    else:
        reason = result.get("reason", "Unknown error")
        return jsonify({"error": f"Failed to save the answer: {reason}"}), 500

@app.route("/debug", methods=["GET"])
def debug_info():
    qa_pairs = fetch_qa_database()
    return jsonify({
        "markdown_files": md_paths,
        "qa_pairs_count": len(qa_pairs),
        "qa_questions": [q for q, _ in qa_pairs],
        "chunks_count": len(chunks) if chunks else 0,
        "vectorizer_ready": vectorizer is not None
    })

@app.route("/test-watsonx", methods=["GET"])
def test_watsonx():
    try:
        test_question = "What is machine learning?"
        answer = generate_answer_watsonx(test_question)
        return jsonify({
            "success": True,
            "question": test_question,
            "answer": answer,
            "message": "WatsonX deployment is working correctly!"
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e),
            "message": "WatsonX deployment test failed"
        }), 500

@app.route("/watsonx-info", methods=["GET"])
def watsonx_info():
    return jsonify({
        "deployment_id": WATSONX_DEPLOYMENT_ID,
        "region": WATSONX_REGION,
        "endpoint_type": WATSONX_ENDPOINT_TYPE,
        "endpoint_url": f"{get_watsonx_base_url()}/ml/v4/deployments/{WATSONX_DEPLOYMENT_ID}/ai_service?version=2021-05-01",
        "test_url": "/test-watsonx"
    })

@app.route("/", methods=["GET"])
def home():
    return "<h2>Welcome to the WatsonX Chatbot API!</h2><ul>" \
           "<li>POST /ask - Ask a question</li>" \
           "<li>GET /test-watsonx - Test WatsonX connectivity</li>" \
           "<li>GET /watsonx-info - Show WatsonX config info</li>" \
           "</ul>"

if __name__ == "__main__":
    print("Starting Flask application...")
    print("Access the application at: http://localhost:5000")
    print("Test WatsonX at: http://localhost:5000/test-watsonx")
    print("WatsonX info at: http://localhost:5000/watsonx-info")
    app.run(host="0.0.0.0", port=5000, debug=True)