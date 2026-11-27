// PixelVerse – AI chat + helpers
(function () {
  const toggle = document.getElementById("chat-toggle");
  const panel = document.getElementById("chat-panel");
  const closeBtn = document.getElementById("chat-close");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const messages = document.getElementById("chat-messages");

  if (!toggle || !panel) return;

  function openChat() {
    panel.classList.remove("hidden");
    if (input) input.focus();
  }
  function closeChat() {
    panel.classList.add("hidden");
  }

  toggle.addEventListener("click", function () {
    if (panel.classList.contains("hidden")) openChat();
    else closeChat();
  });
  if (closeBtn) closeBtn.addEventListener("click", closeChat);

  function appendMsg(text, who) {
    const div = document.createElement("div");
    div.className = "chat-msg " + who;
    var safe = String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/_(.+?)_/g, "<em>$1</em>")
      .replace(/\n/g, "<br>");
    div.innerHTML = safe;
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;
    return div;
  }

  if (form) {
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      var text = (input.value || "").trim();
      if (!text) return;
      appendMsg(text, "user");
      input.value = "";
      var thinking = appendMsg("Thinking…", "bot");

      try {
        var res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: text }),
        });
        var data = await res.json();
        if (thinking && thinking.parentNode) thinking.parentNode.removeChild(thinking);
        appendMsg(data.reply || "No reply from server.", "bot");
      } catch (err) {
        if (thinking && thinking.parentNode) thinking.parentNode.removeChild(thinking);
        appendMsg("Could not reach the server. Make sure python app.py is still running.", "bot");
      }
    });
  }

  // Navbar scroll
  var nav = document.getElementById("navbar");
  if (nav) {
    window.addEventListener("scroll", function () {
      nav.classList.toggle("scrolled", window.scrollY > 40);
    });
  }
})();
