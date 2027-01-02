import requests

def test_ollama_connection():
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": "mistral",
        "prompt": "Hello, how are you?",
        "max_tokens": 50,
        "stream": False
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            data = response.json()
            print("Ollama response:", data)
        else:
            print(f"Error: Received status code {response.status_code}")
            print("Response text:", response.text)
    except Exception as e:
        print(f"Failed to connect to Ollama server: {e}")

if __name__ == "__main__":
    test_ollama_connection()
