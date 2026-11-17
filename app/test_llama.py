from llama_cpp import Llama

# Step 02: CPU-only local GGUF inference smoke test.
# The model weights are intentionally NOT stored in GitHub.
MODEL_PATH = r"D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf"

llm = Llama(
    model_path=MODEL_PATH,
    n_ctx=2048,
    n_threads=8,
    n_gpu_layers=0,
    verbose=False,
)

result = llm.create_chat_completion(
    messages=[
        {"role": "system", "content": "당신은 한국어로 답변하는 지역난방 전문가입니다."},
        {"role": "user", "content": "지역난방의 원리를 3문장으로 설명해줘."},
    ],
    max_tokens=200,
    temperature=0.2,
)

print(result["choices"][0]["message"]["content"])
