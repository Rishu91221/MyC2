(function () {
  "use strict";

  var DEVICE_ID = window.__DEVICE_ID__;
  var POLL_MS = 2000;
  var seen = {};

  function log(msg, cls) {
    var out = document.getElementById("cmd-output");
    var d = document.createElement("div");
    d.className = "cmd-log-line" + (cls ? " " + cls : "");
    d.textContent = "[" + new Date().toLocaleTimeString() + "] " + msg;
    out.insertBefore(d, out.firstChild);
  }

  function sendCommand(cmd, args, label) {
    var payload = { command: JSON.stringify({ cmd: cmd, args: args }) };
    fetch("/ui/api/devices/" + DEVICE_ID + "/commands", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
    .then(function (r) { return r.json(); })
    .then(function (j) {
      if (j.ok) {
        seen[j.command_id] = { cmd: cmd, args: args, label: label };
        log("queued " + (label || cmd) + " -> " + j.command_id, "queued");
      } else {
        log("error queuing " + (label || cmd) + ": " + JSON.stringify(j), "error");
      }
    })
    .catch(function (e) { log("network error: " + e, "error"); });
  }

  function renderResult(commandId, cmd, args, result, status) {
    var out = document.getElementById("cmd-output");
    var block = document.createElement("div");
    block.className = "output-block";

    var head = document.createElement("div");
    head.className = "output-head";
    var label = seen[commandId] && seen[commandId].label ? seen[commandId].label : cmd;
    head.textContent = label + " (" + (status || "unknown") + ")";
    block.appendChild(head);

    var body;
    if (typeof Renderers !== "undefined" && Renderers[cmd]) {
      body = Renderers[cmd](args, result);
    } else {
      body = Renderers.generic(args, result);
    }
    block.appendChild(body);
    out.insertBefore(block, out.firstChild);
  }

  function poll() {
    fetch("/ui/api/devices/" + DEVICE_ID + "/commands", { credentials: "include" })
      .then(function (r) { return r.json(); })
      .then(function (rows) {
        rows.forEach(function (c) {
          if (!seen[c.command_id]) return;
          if (c.status !== "acked" && c.status !== "failed") return;
          var info = seen[c.command_id];
          if (info.rendered) return;
          info.rendered = true;
          try {
            var parsed = c.result ? JSON.parse(c.result) : null;
            renderResult(c.command_id, info.cmd, info.args, parsed, c.result_status || c.status);
          } catch (e) {
            renderResult(c.command_id, info.cmd, info.args, c.result, "parse_error");
          }
        });
      })
      .catch(function () { /* silent */ });
  }

  document.querySelectorAll(".cmd-btn").forEach(function (b) {
    b.addEventListener("click", function () {
      var cmd = b.dataset.cmd;
      var args = {};
      try { args = JSON.parse(b.dataset.args || "{}"); } catch (e) { args = {}; }
      var label = b.textContent.trim();

      if (b.classList.contains("stream-btn")) {
        var streamType = b.dataset.stream;
        var startCmd = cmd;
        var startArgs = args;
        fetch("/ui/api/devices/" + DEVICE_ID + "/commands", {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ command: JSON.stringify({ cmd: startCmd, args: startArgs }) })
        }).then(function (r) { return r.json(); })
          .then(function (j) {
            if (j.ok) {
              log("stream " + streamType + " start queued", "queued");
              openStream(streamType);
            } else {
              log("stream start failed: " + JSON.stringify(j), "error");
            }
          });
        return;
      }

      sendCommand(cmd, args, label);
    });
  });

  document.getElementById("cmd-send-custom").addEventListener("click", function () {
    var text = document.getElementById("cmd-custom").value.trim();
    if (!text) return;
    try {
      var obj = JSON.parse(text);
      if (!obj.cmd) { log("missing cmd key", "error"); return; }
      sendCommand(obj.cmd, obj.args || {}, "custom:" + obj.cmd);
    } catch (e) {
      log("invalid JSON: " + e.message, "error");
    }
  });

  var currentStream = null;

  function openStream(type) {
    var panel = document.getElementById("stream-panel");
    var label = document.getElementById("stream-type");
    var img = document.getElementById("stream-img");
    panel.style.display = "";
    if (currentStream) closeStream();
    currentStream = type;
    label.textContent = type;
    img.style.display = type === "mic" ? "none" : "";
    document.getElementById("stream-audio-status").textContent =
      type === "mic" ? "Mic stream active" : "";
    if (type === "screen" && typeof initScreenStream === "function") {
      window.__streamSocket = initScreenStream(DEVICE_ID);
    } else if (type === "cam" && typeof initCameraStream === "function") {
      window.__streamSocket = initCameraStream(DEVICE_ID);
    } else if (type === "mic" && typeof initMicStream === "function") {
      window.__streamSocket = initMicStream(DEVICE_ID);
    }
  }

  function closeStream() {
    if (window.__streamSocket && window.__streamSocket.disconnect) {
      try { window.__streamSocket.disconnect(); } catch (e) {}
    }
    window.__streamSocket = null;
    if (currentStream) {
      var stopCmd = currentStream === "screen" ? "screen_stream"
                  : currentStream === "cam" ? "cam_stream"
                  : "mic_stream";
      fetch("/ui/api/devices/" + DEVICE_ID + "/commands", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ command: JSON.stringify({ cmd: stopCmd, args: { op: "stop" } }) })
      });
    }
    currentStream = null;
    document.getElementById("stream-panel").style.display = "none";
  }

  var stopBtn = document.getElementById("stream-stop-btn");
  if (stopBtn) stopBtn.addEventListener("click", closeStream);

  setInterval(poll, POLL_MS);
  poll();
})();