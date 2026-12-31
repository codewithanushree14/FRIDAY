import SystemTelemetry from "./SystemTelemetry";
import { apiFetch } from "./api";
import { useState, useEffect, useRef } from "react";
import "./App.css";

function App() {
  const [reminderAlerts, setReminderAlerts] = useState([]);
  const [agentTasks, setAgentTasks] = useState([]);
  async function refreshAgentTasks() {
    try {
      const response = await apiFetch("/tasks?limit=10");
      if (!response.ok) return;
      const data = await response.json();
      setAgentTasks(data.tasks || []);
    } catch {
      // Backend offline: panel simply keeps its last known state.
    }
  }
  useEffect(() => {
    refreshAgentTasks();
    const interval = setInterval(refreshAgentTasks, 10000);
    return () => clearInterval(interval);
  }, []);
  async function actOnTask(task, action) {
    try {
      const response = await apiFetch(`/tasks/${task.id}/${action}`, {
        method: "POST",
      });
      if (!response.ok) return;
      const data = await response.json();
      if (data.reply) {
        setMessages((previous) => [
          ...previous,
          {
            text: data.reply,
            sender: "friday",
            time: new Date().toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
          },
        ]);
      }
      refreshAgentTasks();
    } catch (error) {
      console.error("Task action error:", error);
    }
  }
  async function snoozeReminder(id) {
    try {
      const response = await apiFetch(`/reminders/${id}/snooze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ minutes: 10 }),
      });
      if (response.ok) {
        setReminderAlerts(prev => prev.filter(r => r.id !== id));
      }
    } catch (error) {
      console.error("Reminder snooze error:", error);
    }
  }
  async function acknowledgeReminder(id) {
  try {
    const response = await apiFetch(
      `/reminders/${id}/notified`,
      { method: "POST" }
    );

    if (!response.ok) return;

    const data = await response.json();

    if (data.success) {
      setReminderAlerts(prev =>
        prev.filter(r => r.id !== id)
      );
    }
  } catch (error) {
    console.error("Reminder error:", error);
  }
}
  useEffect(() => {
  let active = true;
  let checking = false;

  async function checkReminders() {
    if (checking) return;
    checking = true;

    try {
      const response = await apiFetch("/reminders/due");

      if (!response.ok) return;

      const data = await response.json();

      if (active) {
        setReminderAlerts(data.reminders || []);
      }
    } catch (error) {
      console.error("Reminder check failed:", error);
    } finally {
      checking = false;
    }
  }

  checkReminders();

  const interval = setInterval(checkReminders, 5000);

  return () => {
    active = false;
    clearInterval(interval);
  };
}, []);
  const [showStartup, setShowStartup] = useState(true);

useEffect(() => {
  const timer = setTimeout(() => {
    setShowStartup(false);
  }, 3000);

  return () => clearTimeout(timer);
}, []);
  const [userName, setUserName] = useState(() => {
  return localStorage.getItem("friday_user_name") ?? "User";
});

useEffect(() => {
  localStorage.setItem("friday_user_name", userName);
}, [userName]);
  const [showSettings, setShowSettings] = useState(false);
  // System telemetry is fetched by the SystemTelemetry component only;
  // a second poller here previously duplicated /system requests and its
  // state was never rendered.
  const [currentTime, setCurrentTime] = useState(new Date());

useEffect(() => {
  const timer = setInterval(() => {
    setCurrentTime(new Date());
  }, 1000);

  return () => clearInterval(timer);
}, []);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voices, setVoices] = useState([]);
  const [voiceSpeed, setVoiceSpeed] = useState(() => {
  return Number(localStorage.getItem("friday_voice_speed")) || 1;
});
const [voicePitch, setVoicePitch] = useState(() => {
  return Number(localStorage.getItem("friday_voice_pitch")) || 1;
});
useEffect(() => {
  localStorage.setItem(
    "friday_voice_pitch",
    String(voicePitch)
  );
}, [voicePitch]);
useEffect(() => {
  localStorage.setItem("friday_voice_speed", String(voiceSpeed));
}, [voiceSpeed]);
const [selectedVoice, setSelectedVoice] = useState(() => {
  return localStorage.getItem("friday_selected_voice") || "";
});
useEffect(() => {
  localStorage.setItem(
    "friday_selected_voice",
    selectedVoice
  );
}, [selectedVoice]);
useEffect(() => {
  if (!("speechSynthesis" in window)) return;

  function loadVoices() {
    setVoices(window.speechSynthesis.getVoices());
  }

  loadVoices();

  window.speechSynthesis.addEventListener(
    "voiceschanged",
    loadVoices
  );

  return () => {
    window.speechSynthesis.removeEventListener(
      "voiceschanged",
      loadVoices
    );
  };
}, []);
  const [isListening, setIsListening] = useState(false);
  const [serverStatus, setServerStatus] = useState("Checking...");
 useEffect(() => {
  async function checkServer() {
    try {
      const response = await apiFetch("/health", {
        signal: AbortSignal.timeout(5000),
      });

      if (!response.ok) {
        throw new Error("Server unavailable");
      }

      setServerStatus("ONLINE");
    } catch {
      setServerStatus("OFFLINE");
    }
  }

  checkServer();

  const interval = setInterval(checkServer, 10000);

  return () => clearInterval(interval);
}, []);
  const [darkMode, setDarkMode] = useState(() => {
  return localStorage.getItem("friday_theme") !== "light";
});

useEffect(() => {
  localStorage.setItem("friday_theme", darkMode ? "dark" : "light");
}, [darkMode]);
  const recognitionRef = useRef(null);
  const chatEndRef = useRef(null);


  const [message, setMessage] = useState("");
  const [chatSearch, setChatSearch] = useState("");
  const [conversations, setConversations] = useState(() => {
  try {
    const saved = localStorage.getItem("friday_conversations");
    const data = saved ? JSON.parse(saved) : [];
    return Array.isArray(data) ? data : [];
  } catch (error) {
    console.error("Chat history loading error:", error);
    return [];
  }
});

const [activeChatId, setActiveChatId] = useState(() => {
  return localStorage.getItem("friday_active_chat");
});
useEffect(() => {
  if (activeChatId) {
    localStorage.setItem("friday_active_chat", activeChatId);
  } else {
    localStorage.removeItem("friday_active_chat");
  }
}, [activeChatId]);
useEffect(() => {
  try {
    localStorage.setItem(
      "friday_conversations",
      JSON.stringify(conversations)
    );
  } catch (error) {
    console.error("Chat history saving error:", error);
  }
}, [conversations]);
 const [messages, setMessages] = useState(() => {
  try {
    const savedMessages = localStorage.getItem("friday_messages");
    const data = savedMessages ? JSON.parse(savedMessages) : [];
    return Array.isArray(data) ? data : [];
  } catch (error) {
    console.error("Saved messages loading error:", error);
    return [];
  }
});
useEffect(() => {
  try {
    localStorage.setItem(
      "friday_messages",
      JSON.stringify(messages)
    );
  } catch (error) {
    console.error("Message saving error:", error);
  }
}, [messages]);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
  if (messages.length === 0) return;
  refreshAgentTasks();

  const chatId = activeChatId || Date.now().toString();

  if (!activeChatId) {
    setActiveChatId(chatId);
  }

setConversations((previous) => {
  const existingChat = previous.find(
    (chat) => chat.id === chatId
  );

  const savedChat = {
    id: chatId,
    title: existingChat?.customTitle
      ? existingChat.title
      : messages[0].text.slice(0, 30),
    customTitle: existingChat?.customTitle || false,
    messages: messages
  };

  return [
    savedChat,
    ...previous.filter((chat) => chat.id !== chatId)
  ];
});
}, [messages, activeChatId]);
  const [autoSpeak, setAutoSpeak] = useState(() => {
  return localStorage.getItem("friday_voice") === "true";
});
useEffect(() => {
  localStorage.setItem("friday_voice", String(autoSpeak));
}, [autoSpeak]);
  useEffect(() => {
  chatEndRef.current?.scrollIntoView({
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "auto"
      : "smooth",
  });
}, [messages, loading]);

 function getGreeting() {
  const hour = new Date().getHours();

  if (hour >= 5 && hour < 12) {
    return "Good morning";
  }

  if (hour >= 12 && hour < 17) {
    return "Good afternoon";
  }

  if (hour >= 17 && hour < 21) {
    return "Good evening";
  }

  return "Hello";
}
    function speakResponse(text) {
  if (!("speechSynthesis" in window)) {
    alert("Voice output is not supported in this browser.");
    return;
  }

  window.speechSynthesis.cancel();

  const speech = new SpeechSynthesisUtterance(text);

  speech.lang = "en-IN";
  speech.rate = voiceSpeed;
  speech.pitch = voicePitch;
  speech.volume = 1;
  const chosenVoice = voices.find(
  (voice) => voice.voiceURI === selectedVoice
);

if (chosenVoice) {
  speech.voice = chosenVoice;
  speech.lang = chosenVoice.lang;
}

speech.onstart = () => setIsSpeaking(true);
speech.onend = () => setIsSpeaking(false);
speech.onerror = () => setIsSpeaking(false);

window.speechSynthesis.speak(speech);
}

function startListening() {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {
    alert("Voice input is not supported in this browser.");
    return;
  }

  const recognition = new SpeechRecognition();
  recognitionRef.current = recognition;

  recognition.lang = "en-IN";
  recognition.continuous = false;
  recognition.interimResults = false;

  recognition.onresult = (event) => {
    const spokenText = event.results[0][0].transcript;
    setMessage(spokenText);
  };

  recognition.onerror = () => {
    alert("Could not recognise your voice. Please try again.");
  };

  recognition.start();
setIsListening(true);

 recognition.onend = () => {
  setIsListening(false);
};
}

function clearAllConversations() {
   if (window.confirm(
    "Are you sure you want to delete ALL conversations? This cannot be undone."
  )) {
    setConversations([]);
    setMessages([]);
    setActiveChatId(null);
    setMessage("");
    setChatSearch("");

    localStorage.removeItem("friday_conversations");
    localStorage.removeItem("friday_messages");
    localStorage.removeItem("friday_active_chat");
  }
 }
 async function clearAllMemories() {
  const confirmed = window.confirm(
    "Are you sure you want to delete ALL saved facts? This cannot be undone."
  );

  if (!confirmed) return;

  try {
    const response = await apiFetch("/memory", { method: "DELETE" });

    if (!response.ok) {
      throw new Error("Unable to clear memories");
    }

    alert("All saved facts have been deleted.");

  } catch (error) {
    console.error("Memory clearing error:", error);
    alert("Unable to clear memories.");
  }
}
 async function forgetMemory() {
  try {
    const response = await apiFetch("/memory");

    if (!response.ok) {
      throw new Error("Unable to load memories");
    }

    const data = await response.json();

    if (!data.facts || data.facts.length === 0) {
      alert("No saved memories to delete.");
      return;
    }

    const memoryList = data.facts
      .map((fact, index) => `${index + 1}. ${fact}`)
      .join("\n");

    const choice = window.prompt(
      "Select the memory number to delete:\n\n" +
      memoryList
    );

    if (choice === null) return;

    const index = Number(choice) - 1;

    if (
      !Number.isInteger(index) ||
      index < 0 ||
      index >= data.facts.length
    ) {
      alert("Invalid memory number.");
      return;
    }

    if (!window.confirm(
      `Delete this memory?\n\n${data.facts[index]}`
    )) return;

    const deleteResponse = await apiFetch(`/memory/${index}`, {
      method: "DELETE",
    });

    if (!deleteResponse.ok) {
      throw new Error("Unable to delete memory");
    }

    alert("Memory deleted successfully!");

  } catch (error) {
    console.error("Memory deletion error:", error);
    alert("Unable to delete memory.");
  }
}
    async function rememberFact() {
  const fact = window.prompt(
    "What would you like FRIDAY to remember?"
  );

  if (!fact || !fact.trim()) return;

  try {
    const response = await apiFetch("/memory", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        fact: fact.trim(),
      }),
    });

    if (!response.ok) {
      throw new Error("Memory could not be saved");
    }

    alert("FRIDAY has saved your memory!");
  } catch (error) {
    console.error(error);
    alert("Unable to save memory. Check the backend.");
  }
}
function exportConversation() {
   if (messages.length === 0) {
    alert("No conversation to export.");
    return;
  }

  const chat = conversations.find(
    (item) => item.id === activeChatId
  );

  const title = chat?.title || "FRIDAY Conversation";

  const content = messages.map((msg) => {
    const sender = msg.sender === "user" ? "You" : "FRIDAY";

    return `${sender} (${msg.time || ""}):\n${msg.text}`;
  }).join("\n\n");

  const blob = new Blob(
    [`${title}\n\n${content}`],
    { type: "text/plain;charset=utf-8" }
  );

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = url;
  const safeTitle = title
  // oxlint-disable-next-line no-control-regex -- intentionally stripping control chars from a filename
  .replace(/[<>:"/\\|?*\x00-\x1F]/g, "")
  .trim()
  .replace(/\s+/g, "_");

link.download = `FRIDAY_${safeTitle || "Conversation"}.txt`;
  link.click();

  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
  
   function renameConversation(chatId) {
  const chat = conversations.find(
    (item) => item.id === chatId
  );

  if (!chat) return;

  const newTitle = window.prompt(
    "Enter a new conversation name:",
    chat.title
  );

  if (!newTitle || !newTitle.trim()) return;

  setConversations((previous) =>
    previous.map((item) =>
      item.id === chatId
        ? {
            ...item,
            title: newTitle.trim(),
            customTitle: true
          }
        : item
    )
  );
}
   async function sendMessage(e) {
    e.preventDefault();

    if (!message.trim() || loading) return;

    const userMessage = message.trim();

    
    setMessages((previous) => [
      ...previous,
      {
  text: userMessage,
  sender: "user",
  time: new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit"
  })
}
    ]);

    setMessage("");
    setLoading(true);

    try {
      
      const response = await apiFetch("/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: userMessage,
          history: messages.slice(-12),
        }),
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        const err = new Error(
          response.status === 502
            ? "I reached the FRIDAY backend, but the local AI model (Ollama) did not respond. Is Ollama running with the llama3.2:3b model? Commands like \"what time is it\" still work meanwhile."
            : `The backend returned an error (${response.status})${
                errData.detail ? `: ${errData.detail}` : ""
              }.`
        );
        err.isBackendError = true;
        throw err;
      }

      const data = await response.json();
      if (autoSpeak) {
  try {
    speakResponse(data.reply);
  } catch (voiceError) {
    console.error("FRIDAY VOICE ERROR:", voiceError);
  }
}

      setMessages((previous) => [
        ...previous,
        {
  text: data.reply,
  sender: "friday",
  time: new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit"
  })
}
      ]);

    } catch (error) {
      console.error("FRIDAY FRONTEND ERROR:", error);
      setMessages((previous) => [
        ...previous,
        {
          text: error.isBackendError
            ? error.message
            : "Sorry, I couldn't connect to my server. Please check that the backend is running.",
          sender: "friday"
        }
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className={`app ${darkMode ? "dark" : "light"}`}>
      {showStartup && (
  <div className="startup-screen">
    <div className="startup-core">
      <div className="startup-ring ring-one"></div>
      <div className="startup-ring ring-two"></div>

      <img
        src="/FRIDAY.ico"
        alt="FRIDAY"
        className="startup-logo"
      />
    </div>

    <h1>F.R.I.D.A.Y.</h1>

    <p className="startup-subtitle">
      PERSONAL AI SYSTEM
    </p>

    <div className="startup-logs">
      <p>[ OK ] INTERFACE INITIALISED</p>
      <p>[ OK ] HUD ACTIVATED</p>
      <p>[ OK ] VISUAL SYSTEM READY</p>
    </div>

    <div className="startup-progress">
      <div className="startup-progress-fill"></div>
    </div>

    <p className="startup-status">
      INITIALISING INTERFACE...
    </p>

    <button
      className="startup-skip"
      onClick={() => setShowStartup(false)}
    >
      Skip Intro
    </button>
  </div>
)}
      <aside className="sidebar">
        <h2>FRIDAY</h2>
        <p className="subtitle">AI ASSISTANT</p>

   <button
  className="new-chat"
  disabled={loading}
  onClick={() => {
    if (messages.length > 0) {
      const chatId = activeChatId || Date.now().toString();

      setConversations((previous) => {
  const existingChat = previous.find(
    (chat) => chat.id === chatId
  );

  const savedChat = {
    id: chatId,
    title: existingChat?.customTitle
      ? existingChat.title
      : messages[0].text.slice(0, 30),
    customTitle: existingChat?.customTitle || false,
    messages: messages
  };

  return [
    savedChat,
    ...previous.filter((chat) => chat.id !== chatId)
  ];
});
    }

    setMessages([]);
    setActiveChatId(null);
    setMessage("");
  }}
>
  + New Chat
</button>
<button
  className="delete-chat"
  disabled={loading || messages.length === 0}
  onClick={() => {
    if (window.confirm("Permanently delete this conversation?")) {
      setConversations((previous) =>
        previous.filter((chat) => chat.id !== activeChatId)
      );

      setMessages([]);
      setActiveChatId(null);
      setMessage("");
      localStorage.removeItem("friday_messages");
    }
  }}
>
  Delete Conversation
</button>
<div className="voice-settings">
  <button
  type="button"
  className="export-chat"
  disabled={loading || messages.length === 0}
  onClick={exportConversation}
>
  ⬇ Export Conversation
</button>
<button
  type="button"
  className="clear-all-chats"
  disabled={loading || conversations.length === 0}
  onClick={clearAllConversations}
>
  Clear All Conversations
</button>
<button
  type="button"
  className="remember-btn"
  disabled={loading}
  onClick={rememberFact}
>
  🧠 Remember Information
</button>
<button
  type="button"
  className="forget-memory-btn"
  disabled={loading}
  onClick={forgetMemory}
>
  🗑️ Forget Memory
</button>
<button
  type="button"
  className="clear-memory-btn"
  disabled={loading}
  onClick={clearAllMemories}
>
  Clear All Memories
</button>
  <div className="chat-history">
  <h3>Chat History</h3>
  <input
  type="text"
  className="chat-search"
  aria-label="Search conversations"
  placeholder="Search conversations..."
  value={chatSearch}
  onChange={(e) => setChatSearch(e.target.value)}
/>

  {conversations.length === 0 && (
    <p>No saved conversations</p>
  )}
  {conversations.length > 0 &&
  !conversations.some((chat) =>
    chat.title.toLowerCase().includes(
      chatSearch.toLowerCase().trim()
    ) ||
    chat.messages.some((msg) =>
      msg.text.toLowerCase().includes(
        chatSearch.toLowerCase().trim()
      )
    )
  ) && (
    <p>No matching conversations</p>
  )}

{conversations
  .filter((chat) =>
  chat.title.toLowerCase().includes(
    chatSearch.toLowerCase().trim()
  ) ||
  chat.messages.some((msg) =>
    msg.text.toLowerCase().includes(
      chatSearch.toLowerCase().trim()
    )
  )
)
  .map((chat) => (
  <div className="history-row" key={chat.id}>
    <button
      className={`history-item ${
        activeChatId === chat.id ? "active" : ""
      }`}
      disabled={loading}
      onClick={() => {
        setMessages(chat.messages);
        setActiveChatId(chat.id);
      }}
    >
      💬 {chat.title}
    </button>

    <button
      type="button"
      className="rename-chat"
      title="Rename Conversation"
      aria-label={`Rename conversation: ${chat.title}`}
      disabled={loading}
      onClick={() => renameConversation(chat.id)}
    >
      ✏️
    </button>
  </div>
))}
</div>
<div className="profile-settings">
  <h3>Personalisation</h3>

  <label htmlFor="user-name">Your Name</label>

  <input
    id="user-name"
    type="text"
    className="name-input"
    value={userName}
    onChange={(e) => setUserName(e.target.value)}
    placeholder="Enter your name"
    maxLength={40}
  />

  <p className="settings-note">
    Your name is saved automatically.
  </p>
</div>
<div className="agent-activity" aria-label="Agent activity">
  <h3>Agent Activity</h3>
  {agentTasks.length === 0 ? (
    <p>No agent tasks yet</p>
  ) : (
    <ul className="agent-task-list">
      {agentTasks.slice(0, 6).map((task) => (
        <li key={task.id} className="agent-task">
          <span>
            {task.tool} · {task.state}
          </span>
          {task.state === "AWAITING_APPROVAL" && (
            <span className="agent-task-actions">
              <button
                type="button"
                onClick={() => actOnTask(task, "approve")}
                aria-label={`Approve ${task.tool} task`}
              >
                Approve
              </button>
              <button
                type="button"
                onClick={() => actOnTask(task, "cancel")}
                aria-label={`Cancel ${task.tool} task`}
              >
                Cancel
              </button>
            </span>
          )}
        </li>
      ))}
    </ul>
  )}
</div>
  <label>FRIDAY's Voice</label>
  <button
  type="button"
  className="settings-toggle"
  onClick={() => setShowSettings(prev => !prev)}
  aria-expanded={showSettings}
>
  ⚙ Settings {showSettings ? "▲" : "▼"}
</button>

<div hidden={!showSettings}>

  <select
    aria-label="FRIDAY voice"
    value={selectedVoice}
    onChange={(e) => setSelectedVoice(e.target.value)}
  >
    <option value="">Default Voice</option>

    {voices.map((voice) => (
      <option
        key={voice.voiceURI}
        value={voice.voiceURI}
      >
        {voice.name} ({voice.lang})
      </option>
    ))}
  </select>
  <label className="speed-label">
  Voice Speed: {voiceSpeed.toFixed(1)}x
</label>

<input
  type="range"
  aria-label="Voice speed"
  min="0.5"
  max="2"
  step="0.1"
  value={voiceSpeed}
  onChange={(e) => setVoiceSpeed(Number(e.target.value))}
/>
<label className="speed-label">
  Voice Pitch: {voicePitch.toFixed(1)}
</label>

<input
  type="range"
  aria-label="Voice pitch"
  min="0.5"
  max="2"
  step="0.1"
  value={voicePitch}
  onChange={(e) => setVoicePitch(Number(e.target.value))}
/>
<button
  type="button"
  className="reset-voice"
  onClick={() => {
    setSelectedVoice("");
    setVoiceSpeed(1);
    setVoicePitch(1);
  }}
>
  Reset Voice Settings
</button>
</div>
</div>
        <div className="side-bottom">
          <p>Personal AI Assistant</p>
          <span>Version 1.0</span>
        </div>
      </aside>

      <main className="main">
        <header>
  <div className="friday-brand">
  <img
    src="/FRIDAY.ico"
    alt="FRIDAY AI Logo"
    className={`friday-logo ${loading ? "friday-thinking" : ""}`}
  />
  <span>FRIDAY / COMMAND CENTRE</span>
  {isSpeaking && (
  <div className="voice-wave" aria-label="FRIDAY is speaking">
    <span></span>
    <span></span>
    <span></span>
    <span></span>
    <span></span>
    <span></span>
    <span></span>
  </div>
)}
</div>

  <div className="header-actions">
    <button
  type="button"
  className="theme-toggle"
  onClick={() => setAutoSpeak((previous) => !previous)}
>
  {autoSpeak ? "🔊 Voice ON" : "🔇 Voice OFF"}
</button>
    <button
      className="theme-toggle"
      onClick={() => setDarkMode((previous) => !previous)}
    >
      {darkMode ? "☀️ Light Mode" : "🌙 Dark Mode"}
    </button>

<div
  aria-live="polite"
  className={`friday-status ${
    serverStatus.toLowerCase() === "online"
      ? isListening
        ? "listening"
        : loading
          ? "thinking"
          : isSpeaking
            ? "speaking"
            : "online"
      : serverStatus === "Checking..."
        ? "connecting"
        : "offline"
  }`}
>
  <span className="status-dot"></span>

  {serverStatus.toLowerCase() === "online"
    ? isListening
      ? "LISTENING"
      : loading
        ? "THINKING"
        : isSpeaking
          ? "SPEAKING"
          : "ONLINE"
    : serverStatus === "Checking..."
      ? "CONNECTING"
      : "OFFLINE"}
      </div>
</div>
</header>

        <section className="hud-core-panel">

  <div className="hud-panel-title">
    NEURAL INTERFACE // 01
  </div>

  <div className={`friday-core ${
    isListening
      ? "core-listening"
      : loading
      ? "core-thinking"
      : isSpeaking
      ? "core-speaking"
      : "core-idle"
  }`}>
    <div className="core-ring outer-ring"></div>
    <div className="core-ring inner-ring"></div>

    <img
      src="/FRIDAY.ico"
      alt="FRIDAY AI Core"
      className="core-logo"
    />
  </div>

  <div className="hud-core-status">
    {isListening
      ? "LISTENING TO COMMAND"
      : loading
      ? "PROCESSING REQUEST"
      : isSpeaking
      ? "TRANSMITTING RESPONSE"
      : "AWAITING COMMAND"}
  </div>

</section>

<section className="chat">
  {messages.length === 0 ? (
    <div className="welcome">
              <h1>{getGreeting()}, {userName.trim() || "User"}.</h1>
              <div className="friday-clock">
  {currentTime.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true
  })}
</div>

<div className="friday-date">
  {currentTime.toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric"
  })}
</div>
              <p>FRIDAY at your service. How may I assist you today?</p>
              <div className="system-info">
  <div className="system-item">
    <span>VERSION</span>
    <strong>1.2.0</strong>
  </div>

  <div className="system-item">
    <span>AI MODEL</span>
    <strong>Llama 3.2</strong>
  </div>

  <div className="system-item">
    <span>MODE</span>
    <strong>LOCAL AI</strong>
  </div>
</div>
              <p className="hint">
                Your workspace is ready. Start a conversation!
              </p>
              <div className="suggestions">
  <button type="button" onClick={() => setMessage("What can you do?")}>
    What can you do?
  </button>

  <button type="button" onClick={() => setMessage("Explain Data Science.")}>
    Explain Data Science
  </button>

  <button type="button" onClick={() => setMessage("Tell me something interesting.")}>
    Tell me something interesting
  </button>
</div>
            </div>
          ) : (
            messages.map((msg, index) => (
              <div className="message" key={index}>
                <strong>
                  {msg.sender === "user" ? "You" : "FRIDAY"}
                </strong>
                <p>{msg.text}</p>
                {msg.time && (
  <small className="message-time">
    {msg.time}
  </small>
)}

{msg.sender === "friday" && (
  <button
    type="button"
    className="copy-btn"
    onClick={() => {
      navigator.clipboard.writeText(msg.text);
    }}
  >
    Copy
  </button>
)}
{msg.sender === "friday" && (
  <button
    type="button"
    className="copy-btn"
    onClick={() => speakResponse(msg.text)}
  >
    🔊 Listen
  </button>
)}
{msg.sender === "friday" && (
  <button
    type="button"
    className="copy-btn"
    onClick={() => {
  window.speechSynthesis.cancel();
  setIsSpeaking(false);
}}
  >
    ⏹ Stop Speaking
  </button>
)}
              </div>
            ))
          )}

        {loading && (
  <div className="message typing">
    <strong>FRIDAY</strong>
    <p>FRIDAY is thinking...</p>
    <div className="typing-dots">
      <span></span>
      <span></span>
      <span></span>
    </div>
  </div>
)}
<div ref={chatEndRef}></div>
        </section>

        <form className="input-area" onSubmit={sendMessage}>
          <input
            type="text"
            aria-label="Message FRIDAY"
            placeholder="Ask FRIDAY anything..."
            onKeyDown={(e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage(e);
  }
}}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            disabled={loading}
          />
          <button
  type="button"
  onClick={() => setMessage("")}
  disabled={!message.trim() || loading}
  title="Clear input"
  aria-label="Clear input"
>
  ✕
</button>
          <button
  type="button"
  onClick={() => {
    if (isListening) {
      recognitionRef.current?.stop();
    } else {
      startListening();
    }
  }}
  disabled={loading}
  title={isListening ? "Stop listening" : "Start listening"}
  aria-label={isListening ? "Stop listening" : "Start voice input"}
  aria-pressed={isListening}
>
  {isListening ? "⏹ Stop" : "🎤"}
</button>

          <button type="submit" disabled={loading}>
            {loading ? "Sending..." : "Send ➤"}
          </button>
        </form>
        <p className="character-count">
  {message.length} characters
</p>

        <p className="footer">
          FRIDAY AI Assistant · Connected to local backend
        </p>
      </main><aside className="hud-telemetry-panel">

  <div className="hud-panel-title">
    SYSTEM TELEMETRY // 02
  </div>
<SystemTelemetry />
</aside>

{reminderAlerts.length > 0 && (
  <div className="reminder-alerts">
    {reminderAlerts.map(reminder => (
      <div className="reminder-popup" key={reminder.id}>
        <h3>🔔 FRIDAY // REMINDER</h3>
        <p>{reminder.task}</p>
        <small>
          {reminder.date} | {reminder.time}
        </small>

        <button
          onClick={() => acknowledgeReminder(reminder.id)}
        >
          ACKNOWLEDGE
        </button>
        <button
          onClick={() => snoozeReminder(reminder.id)}
        >
          SNOOZE 10 MIN
        </button>
      </div>
    ))}
  </div>
)}

    </div>
  );
}

export default App;
