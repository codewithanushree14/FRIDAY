import { useState } from "react";
import { getBrowserReply } from "./browserAI";

export default function BrowserDemo() {
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("AI ready to load");

  async function sendMessage(e) {
    e.preventDefault();

    if (!message.trim() || loading) return;

    const userMessage = message.trim();

    setLoading(true);
    setStatus("Preparing response...");

    try {
      const reply = await getBrowserReply(
        userMessage,
        messages,
        (progress) => setStatus(progress.text)
      );

      setMessages((previous) => [
        ...previous,
        { sender: "user", text: userMessage },
        { sender: "friday", text: reply }
      ]);

      setMessage("");
      setStatus("ONLINE");
    } catch (error) {
      console.error(error);
      setStatus("AI unavailable. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="browser-demo">
      <h1>FRIDAY</h1>
      <p>Personal AI Assistant — Web Demo</p>
      <p>{status}</p>
      <p>The first message downloads the AI model.</p>

      <section className="demo-chat">
        {messages.map((msg, index) => (
          <div key={index}>
            <strong>
              {msg.sender === "user" ? "You" : "FRIDAY"}
            </strong>
            <p>{msg.text}</p>
          </div>
        ))}
      </section>

      <form onSubmit={sendMessage}>
        <input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Ask FRIDAY something..."
          disabled={loading}
        />

        <button type="submit" disabled={loading}>
          {loading ? "Processing..." : "Send"}
        </button>
      </form>
    </div>
  );
}