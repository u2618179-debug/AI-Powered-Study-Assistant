import requests
import json

url = "http://localhost:11434/api/chat"

payload = {
    "model": "qwen2.5:0.5b-instruct",
    "messages": [
        {
            "role": "user",
            "content": "Explain binary numbers in two simple sentences."
        }
    ],
    "stream": False
}

try:
    response = requests.post(
        url,
        json=payload,
        timeout=120
    )

    print("HTTP Status Code:", response.status_code)

    response.raise_for_status()

    data = response.json()

    print("\nREQUEST JSON:")
    print(json.dumps(payload, indent=2))

    print("\nRESPONSE JSON:")
    print(json.dumps(data, indent=2, ensure_ascii=False))

except requests.exceptions.RequestException as e:
    print("Request failed:", e)
