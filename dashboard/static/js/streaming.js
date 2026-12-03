(function () {
  "use strict";

  function b64ToBytes(b64) {
    var bin = atob(b64);
    var len = bin.length;
    var out = new Uint8Array(len);
    for (var i = 0; i < len; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  function b64ToBlobUrl(b64, mime) {
    var bytes = b64ToBytes(b64);
    return URL.createObjectURL(new Blob([bytes], { type: mime }));
  }

  function attachImageStream(deviceId, eventName, imgElementId, mime) {
    var socket = io({ transports: ["websocket", "polling"] });
    socket.on("connect", function () {
      socket.emit("join_device_room", { device_id: deviceId });
    });
    socket.on(eventName, function (payload) {
      if (!payload || !payload.data) return;
      var img = document.getElementById(imgElementId);
      if (!img) return;
      var url = b64ToBlobUrl(payload.data, mime);
      var old = img.getAttribute("data-blob-url");
      img.src = url;
      img.setAttribute("data-blob-url", url);
      if (old) { try { URL.revokeObjectURL(old); } catch (e) {} }
      var seqEl = document.getElementById(imgElementId + "-seq");
      if (seqEl) seqEl.textContent = payload.seq != null ? payload.seq : "";
      var tsEl = document.getElementById(imgElementId + "-ts");
      if (tsEl && payload.ts)
        tsEl.textContent = new Date(payload.ts).toLocaleTimeString();
    });
    return socket;
  }

  function initScreenStream(deviceId) {
    return attachImageStream(deviceId, "screen_frame", "screen-frame",
                             "image/jpeg");
  }

  function initCameraStream(deviceId) {
    return attachImageStream(deviceId, "cam_frame", "cam-frame",
                             "image/jpeg");
  }

  function initMicStream(deviceId) {
    var socket = io({ transports: ["websocket", "polling"] });
    var audioCtx = null;
    var nextTime = 0;

    function ensureCtx() {
      if (!audioCtx) {
        var Ctx = window.AudioContext || window.webkitAudioContext;
        audioCtx = new Ctx({ sampleRate: 16000 });
        nextTime = audioCtx.currentTime;
      }
      return audioCtx;
    }

    socket.on("connect", function () {
      socket.emit("join_device_room", { device_id: deviceId });
    });

    socket.on("mic_frame", function (payload) {
      if (!payload || !payload.data) return;
      try {
        var ctx = ensureCtx();
        if (ctx.state === "suspended") ctx.resume();
        var bytes = b64ToBytes(payload.data);
        var samples = new Int16Array(bytes.buffer, bytes.byteOffset,
                                     bytes.byteLength / 2);
        var floats = new Float32Array(samples.length);
        for (var i = 0; i < samples.length; i++)
          floats[i] = samples[i] / 32768.0;
        var buffer = ctx.createBuffer(1, floats.length, 16000);
        buffer.copyToChannel(floats, 0);
        var src = ctx.createBufferSource();
        src.buffer = buffer;
        src.connect(ctx.destination);
        var startAt = Math.max(ctx.currentTime, nextTime);
        src.start(startAt);
        nextTime = startAt + buffer.duration;
      } catch (e) {}
    });
    return socket;
  }

  window.initScreenStream = initScreenStream;
  window.initCameraStream = initCameraStream;
  window.initMicStream = initMicStream;
})();
