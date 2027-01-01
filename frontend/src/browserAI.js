import { CreateMLCEngine } from "@mlc-ai/web-llm";

let enginePromise = null;

export async function getBrowserReply(
  message,
  history = [],
  onProgress = () => {}
) {
  if (!enginePromise) {
    enginePromise = CreateMLCEngine(
      "Qwen2.5-0.5B-Instruct-q4f32_1-MLC",
      {
        initProgressCallback: onProgress
      }
    ).catch((error) => {
      enginePromise = null;
      throw error;
    });
  }

  const engine = await enginePromise;

  const response = await engine.chat.completions.create({
    messages: [
      {
        role: "system",
        content:
          "You are FRIDAY, a helpful AI assistant. Give clear, accurate and concise answers."
      },
      ...history.slice(-6).map((item) => ({
        role: item.sender === "friday" ? "assistant" : "user",
        content: item.text.slice(0, 1000)
      })),
      {
        role: "user",
        content: message.slice(0, 2000)
      }
    ],
    temperature: 0.7,
    max_tokens: 256
  });

  return response.choices[0].message.content;
}
