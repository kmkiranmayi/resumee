"""Bidirectional live webcam, microphone, TTS interviewer, and speech-to-text Streamlit v2 component."""

from __future__ import annotations

from typing import Any, Dict, Optional

import streamlit.components.v2 as components_v2

_BOOTH_HTML = """
<div class="booth-shell">
  <div class="booth-top">
    <div class="ai-panel">
      <div class="ai-header">
        <div class="ai-avatar" id="ai-avatar">AI</div>
        <div>
          <div class="ai-meta" id="q-meta">QUESTION 1</div>
          <div class="ai-role" id="q-cat">Technical</div>
        </div>
        <div class="ai-actions">
          <button type="button" class="btn btn-outline" id="btn-speak">Speak Question</button>
          <button type="button" class="btn btn-outline" id="btn-stop-speak">Mute</button>
        </div>
      </div>
      <div class="q-prompt" id="q-prompt">Loading question...</div>
      <div class="status-row">
        <span class="badge" id="cam-status">Camera: Off</span>
        <span class="badge" id="mic-status">Mic: Off</span>
        <span class="badge" id="rec-timer">00:00</span>
        <span class="badge" id="presence-badge">Lighting: -- | Framing: --</span>
      </div>
    </div>
  </div>

  <div class="booth-grid">
    <div class="video-card">
      <div class="video-wrap">
        <video id="live-video" autoplay muted playsinline></video>
        <div class="video-overlay" id="video-placeholder">
          Click "Start Camera & Mic" below to begin your live video feed
        </div>
        <div class="rec-dot" id="rec-dot" style="display:none;">● REC</div>
      </div>
      <div class="meter-row">
        <span class="meter-label">Mic Level</span>
        <div class="meter-track"><div class="meter-fill" id="mic-meter"></div></div>
      </div>
      <div class="btn-row">
        <button type="button" class="btn btn-navy" id="btn-media">Start Camera & Mic</button>
        <button type="button" class="btn btn-outline" id="btn-mirror">Mirror: On</button>
      </div>
      <div id="replay-box" class="replay-box" style="display:none;">
        <div class="replay-head">
          <span>Recorded Answer Replay</span>
          <a id="download-video" class="btn btn-outline" download="interview_answer.webm">Download Video (.webm)</a>
        </div>
        <video id="replay-video" controls playsinline></video>
      </div>
    </div>

    <div class="transcript-card">
      <div class="transcript-head">
        <strong>Live Speech-to-Text & Answer Box</strong>
        <span class="stt-pill" id="stt-status">Speech Captions Ready</span>
      </div>
      <textarea id="transcript-box" rows="9" placeholder="Click 'Start Recording Answer' and speak naturally, or type/edit your answer here..."></textarea>
      <div class="btn-row">
        <button type="button" class="btn btn-primary" id="btn-rec-start">Start Recording Answer</button>
        <button type="button" class="btn btn-danger" id="btn-rec-stop" disabled>Stop & Submit Answer</button>
      </div>
      <div class="btn-row" style="margin-top:6px;">
        <button type="button" class="btn btn-outline" id="btn-submit-text">Submit Typed / Edited Answer</button>
      </div>
      <div class="hint-text" id="media-error"></div>
    </div>
  </div>
</div>
"""

_BOOTH_CSS = """
.booth-shell {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  color: #0F172A;
}
.ai-panel {
  background: linear-gradient(135deg, #0F172A 0%, #1E293B 65%, #312E81 100%);
  color: #FFFFFF;
  border-radius: 14px;
  padding: 16px 18px;
  margin-bottom: 14px;
  box-shadow: 0 8px 22px rgba(15, 23, 42, 0.14);
}
.ai-header {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.ai-avatar {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: linear-gradient(135deg, #2563EB, #4F46E5);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  font-size: 14px;
  border: 2px solid #93C5FD;
}
.ai-avatar.speaking {
  box-shadow: 0 0 0 6px rgba(96, 165, 250, 0.35);
}
.ai-meta {
  font-size: 11px;
  font-weight: 700;
  color: #93C5FD;
  letter-spacing: 0.05em;
}
.ai-role {
  font-size: 14px;
  font-weight: 700;
  color: #FFFFFF;
}
.ai-actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}
.q-prompt {
  margin-top: 12px;
  font-size: 16px;
  line-height: 1.5;
  font-weight: 600;
  color: #F8FAFC;
}
.status-row {
  margin-top: 12px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.badge {
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(148, 163, 184, 0.3);
  color: #E2E8F0;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
}
.booth-grid {
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  gap: 14px;
}
@media (max-width: 820px) {
  .booth-grid { grid-template-columns: 1fr; }
}
.video-card, .transcript-card {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 14px;
  padding: 14px;
  box-shadow: 0 3px 12px rgba(15, 23, 42, 0.05);
}
.video-wrap {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 10;
  background: #0F172A;
  border-radius: 10px;
  overflow: hidden;
}
#live-video {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transform: scaleX(-1);
}
.video-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 16px;
  color: #CBD5E1;
  font-size: 13px;
  background: rgba(15, 23, 42, 0.72);
}
.rec-dot {
  position: absolute;
  top: 10px;
  left: 12px;
  background: rgba(220, 38, 38, 0.9);
  color: #FFFFFF;
  font-size: 11px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 999px;
}
.meter-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
}
.meter-label {
  font-size: 11.5px;
  font-weight: 600;
  color: #475569;
  min-width: 58px;
}
.meter-track {
  flex: 1;
  height: 8px;
  background: #E2E8F0;
  border-radius: 999px;
  overflow: hidden;
}
.meter-fill {
  height: 100%;
  width: 0%;
  background: linear-gradient(90deg, #0D9488, #2563EB);
  transition: width 0.08s linear;
}
.btn-row {
  display: flex;
  gap: 8px;
  margin-top: 10px;
  flex-wrap: wrap;
}
.btn {
  border: none;
  border-radius: 9px;
  padding: 8px 13px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn-primary { background: linear-gradient(135deg, #2563EB, #4F46E5); color: #FFFFFF; flex: 1; }
.btn-danger { background: #DC2626; color: #FFFFFF; flex: 1; }
.btn-navy { background: #0F172A; color: #FFFFFF; flex: 1; }
.btn-outline { background: #F8FAFC; color: #0F172A; border: 1px solid #CBD5E1; }
.ai-panel .btn-outline { background: rgba(255,255,255,0.12); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.28); }
.transcript-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 13px;
}
.stt-pill {
  background: #EFF6FF;
  color: #1D4ED8;
  border: 1px solid #BFDBFE;
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 11px;
  font-weight: 600;
}
#transcript-box {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #CBD5E1;
  border-radius: 10px;
  padding: 10px;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.45;
  resize: vertical;
}
.hint-text {
  margin-top: 8px;
  font-size: 12px;
  color: #B45309;
  min-height: 16px;
}
.replay-box {
  margin-top: 10px;
  border-top: 1px solid #E2E8F0;
  padding-top: 10px;
}
.replay-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
  font-size: 12px;
  font-weight: 600;
}
#replay-video {
  width: 100%;
  border-radius: 8px;
  max-height: 180px;
}
"""

_BOOTH_JS = """
export default function(component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement;

  const qMeta = root.getElementById('q-meta');
  const qCat = root.getElementById('q-cat');
  const qPrompt = root.getElementById('q-prompt');
  const aiAvatar = root.getElementById('ai-avatar');
  const btnSpeak = root.getElementById('btn-speak');
  const btnStopSpeak = root.getElementById('btn-stop-speak');
  const btnMedia = root.getElementById('btn-media');
  const btnMirror = root.getElementById('btn-mirror');
  const liveVideo = root.getElementById('live-video');
  const placeholder = root.getElementById('video-placeholder');
  const recDot = root.getElementById('rec-dot');
  const micMeter = root.getElementById('mic-meter');
  const camStatus = root.getElementById('cam-status');
  const micStatus = root.getElementById('mic-status');
  const recTimer = root.getElementById('rec-timer');
  const presenceBadge = root.getElementById('presence-badge');
  const sttStatus = root.getElementById('stt-status');
  const transcriptBox = root.getElementById('transcript-box');
  const btnRecStart = root.getElementById('btn-rec-start');
  const btnRecStop = root.getElementById('btn-rec-stop');
  const btnSubmitText = root.getElementById('btn-submit-text');
  const mediaError = root.getElementById('media-error');
  const replayBox = root.getElementById('replay-box');
  const replayVideo = root.getElementById('replay-video');
  const downloadLink = root.getElementById('download-video');

  // Safely populate question text via textContent (never innerHTML)
  if (data) {
    if (qMeta) qMeta.textContent = `QUESTION ${data.index || 1} OF ${data.total || 1} • ${data.difficulty || ''}`;
    if (qCat) qCat.textContent = data.category || 'Interview';
    if (qPrompt) qPrompt.textContent = data.prompt || '';
  }

  // Persist live media state on window across Streamlit question reruns
  const state = window.__aiInterviewState || (window.__aiInterviewState = {
    stream: null,
    mirror: true,
    recorder: null,
    chunks: [],
    recognition: null,
    recStartMs: 0,
    timerId: null,
    audioCtx: null,
    analyser: null,
    meterId: null,
    presenceId: null,
    lightingScore: 0,
    presenceScore: 0,
    lastQuestionId: null,
  });

  if (data && data.question_id && state.lastQuestionId !== data.question_id) {
    state.lastQuestionId = data.question_id;
    if (transcriptBox) transcriptBox.value = '';
    if (recTimer) recTimer.textContent = '00:00';
    if (replayBox) replayBox.style.display = 'none';
  }

  function updateMediaBadges() {
    const hasCam = !!(state.stream && state.stream.getVideoTracks().some(t => t.readyState === 'live'));
    const hasMic = !!(state.stream && state.stream.getAudioTracks().some(t => t.readyState === 'live'));
    if (camStatus) camStatus.textContent = hasCam ? 'Camera: Live' : 'Camera: Off';
    if (micStatus) micStatus.textContent = hasMic ? 'Mic: Live' : 'Mic: Off';
    if (placeholder) placeholder.style.display = hasCam ? 'none' : 'flex';
    if (liveVideo && state.stream && liveVideo.srcObject !== state.stream) {
      liveVideo.srcObject = state.stream;
    }
    if (liveVideo) {
      liveVideo.style.transform = state.mirror ? 'scaleX(-1)' : 'scaleX(1)';
    }
    if (btnMirror) btnMirror.textContent = state.mirror ? 'Mirror: On' : 'Mirror: Off';
  }

  function startTelemetryLoops() {
    if (state.meterId) cancelAnimationFrame(state.meterId);
    if (state.presenceId) clearInterval(state.presenceId);

    if (state.stream && state.stream.getAudioTracks().length > 0) {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!state.audioCtx && AudioCtx) state.audioCtx = new AudioCtx();
        if (state.audioCtx) {
          const src = state.audioCtx.createMediaStreamSource(state.stream);
          const analyser = state.audioCtx.createAnalyser();
          analyser.fftSize = 256;
          src.connect(analyser);
          state.analyser = analyser;
          const buf = new Uint8Array(analyser.frequencyBinCount);
          const tick = () => {
            if (!state.analyser || !micMeter) return;
            state.analyser.getByteFrequencyData(buf);
            let sum = 0;
            for (let i = 0; i < buf.length; i++) sum += buf[i];
            const pct = Math.min(100, Math.round((sum / buf.length) * 1.4));
            micMeter.style.width = pct + '%';
            state.meterId = requestAnimationFrame(tick);
          };
          tick();
        }
      } catch (_) {}
    }

    const canvas = document.createElement('canvas');
    canvas.width = 64;
    canvas.height = 48;
    const ctx = canvas.getContext('2d');
    state.presenceId = setInterval(() => {
      if (!liveVideo || !ctx || liveVideo.readyState < 2) return;
      try {
        ctx.drawImage(liveVideo, 0, 0, 64, 48);
        const frame = ctx.getImageData(0, 0, 64, 48).data;
        let lumaSum = 0;
        let centerLuma = 0;
        let centerCount = 0;
        for (let y = 0; y < 48; y++) {
          for (let x = 0; x < 64; x++) {
            const idx = (y * 64 + x) * 4;
            const lum = 0.299 * frame[idx] + 0.587 * frame[idx + 1] + 0.114 * frame[idx + 2];
            lumaSum += lum;
            if (x >= 16 && x <= 48 && y >= 8 && y <= 40) {
              centerLuma += lum;
              centerCount += 1;
            }
          }
        }
        const avgLum = lumaSum / (64 * 48);
        const centerAvg = centerLuma / Math.max(1, centerCount);
        const lightScore = avgLum >= 75 && avgLum <= 210 ? 8.5 : avgLum >= 45 ? 6.5 : 3.5;
        const contrastDelta = Math.abs(centerAvg - avgLum);
        const presScore = contrastDelta >= 5 ? 8.5 : 7.0;
        state.lightingScore = lightScore;
        state.presenceScore = presScore;
        if (presenceBadge) {
          presenceBadge.textContent = `Lighting: ${lightScore.toFixed(1)}/10 | Framing: ${presScore.toFixed(1)}/10`;
        }
      } catch (_) {}
    }, 600);
  }

  updateMediaBadges();
  if (state.stream) startTelemetryLoops();

  function speakCurrentQuestion() {
    if (!('speechSynthesis' in window) || !qPrompt) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(qPrompt.textContent);
    utter.rate = 1.0;
    utter.pitch = 1.0;
    utter.onstart = () => { if (aiAvatar) aiAvatar.classList.add('speaking'); };
    utter.onend = () => { if (aiAvatar) aiAvatar.classList.remove('speaking'); };
    utter.onerror = () => { if (aiAvatar) aiAvatar.classList.remove('speaking'); };
    window.speechSynthesis.speak(utter);
  }

  if (btnSpeak) btnSpeak.onclick = speakCurrentQuestion;
  if (btnStopSpeak) btnStopSpeak.onclick = () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    if (aiAvatar) aiAvatar.classList.remove('speaking');
  };

  if (btnMirror) btnMirror.onclick = () => {
    state.mirror = !state.mirror;
    updateMediaBadges();
  };

  if (btnMedia) btnMedia.onclick = async () => {
    if (mediaError) mediaError.textContent = '';
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      if (mediaError) mediaError.textContent = 'Camera/Mic API unavailable in this browser context. You can still type or use the audio input below.';
      return;
    }
    try {
      if (state.stream) {
        state.stream.getTracks().forEach(t => t.stop());
      }
      state.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: true });
      updateMediaBadges();
      startTelemetryLoops();
    } catch (err) {
      if (mediaError) mediaError.textContent = 'Camera/Mic permission denied or no device found (' + err.message + '). You can still submit typed or audio answers.';
    }
  };

  function emitSubmission(durationSec) {
    const hasCam = !!(state.stream && state.stream.getVideoTracks().some(t => t.readyState === 'live'));
    const hasMic = !!(state.stream && state.stream.getAudioTracks().some(t => t.readyState === 'live'));
    const payload = {
      question_id: data ? data.question_id : '',
      transcript: transcriptBox ? transcriptBox.value.trim() : '',
      duration_sec: durationSec,
      camera_active: hasCam,
      mic_active: hasMic,
      lighting_score: hasCam ? (state.lightingScore || 7.5) : 0.0,
      presence_score: hasCam ? (state.presenceScore || 7.5) : 0.0,
      submitted_at: Date.now(),
    };
    setTriggerValue('submission', JSON.stringify(payload));
  }

  if (btnRecStart) btnRecStart.onclick = () => {
    if (mediaError) mediaError.textContent = '';
    state.recStartMs = Date.now();
    state.chunks = [];
    if (recDot) recDot.style.display = 'block';
    if (btnRecStart) btnRecStart.disabled = true;
    if (btnRecStop) btnRecStop.disabled = false;

    if (state.timerId) clearInterval(state.timerId);
    state.timerId = setInterval(() => {
      const elapsed = Math.floor((Date.now() - state.recStartMs) / 1000);
      const mm = String(Math.floor(elapsed / 60)).padStart(2, '0');
      const ss = String(elapsed % 60).padStart(2, '0');
      if (recTimer) recTimer.textContent = `${mm}:${ss}`;
    }, 500);

    // Live Speech-to-Text (Chrome / Edge Web Speech API)
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec) {
      try {
        const rec = new SpeechRec();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = 'en-US';
        let finalText = transcriptBox ? transcriptBox.value : '';
        rec.onresult = (event) => {
          let interim = '';
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const chunk = event.results[i][0].transcript;
            if (event.results[i].isFinal) finalText += (finalText ? ' ' : '') + chunk.trim();
            else interim += chunk;
          }
          if (transcriptBox) transcriptBox.value = (finalText + (interim ? ' ' + interim : '')).trim();
        };
        rec.onerror = () => { if (sttStatus) sttStatus.textContent = 'Speech Captions Paused'; };
        rec.start();
        state.recognition = rec;
        if (sttStatus) sttStatus.textContent = 'Listening Live...';
      } catch (_) {}
    } else if (sttStatus) {
      sttStatus.textContent = 'Browser STT Unavailable — Type or use Mic below';
    }

    // Record live video+audio locally if stream active
    if (state.stream && window.MediaRecorder) {
      try {
        const mr = new MediaRecorder(state.stream);
        mr.ondataavailable = (e) => { if (e.data && e.data.size > 0) state.chunks.push(e.data); };
        mr.onstop = () => {
          if (state.chunks.length > 0 && replayBox && replayVideo && downloadLink) {
            const blob = new Blob(state.chunks, { type: 'video/webm' });
            const url = URL.createObjectURL(blob);
            replayVideo.src = url;
            downloadLink.href = url;
            replayBox.style.display = 'block';
          }
        };
        mr.start(500);
        state.recorder = mr;
      } catch (_) {}
    }
  };

  if (btnRecStop) btnRecStop.onclick = () => {
    const durationSec = Math.max(1, (Date.now() - state.recStartMs) / 1000);
    if (state.timerId) clearInterval(state.timerId);
    if (recDot) recDot.style.display = 'none';
    if (btnRecStart) btnRecStart.disabled = false;
    if (btnRecStop) btnRecStop.disabled = true;
    if (sttStatus) sttStatus.textContent = 'Answer Captured';

    if (state.recognition) {
      try { state.recognition.stop(); } catch (_) {}
      state.recognition = null;
    }
    if (state.recorder && state.recorder.state !== 'inactive') {
      try { state.recorder.stop(); } catch (_) {}
    }
    emitSubmission(durationSec);
  };

  if (btnSubmitText) btnSubmitText.onclick = () => {
    const durationSec = state.recStartMs ? Math.max(5, (Date.now() - state.recStartMs) / 1000) : 30;
    emitSubmission(durationSec);
  };
}
"""

_INTERVIEW_BOOTH = components_v2.component(
    "live_video_interview_booth",
    html=_BOOTH_HTML,
    css=_BOOTH_CSS,
    js=_BOOTH_JS,
    isolate_styles=True,
)


def render_live_video_interview_booth(
    question_id: str,
    index: int,
    total: int,
    category: str,
    difficulty: str,
    prompt: str,
    key: str = "live_interview_booth",
) -> Optional[str]:
    """Mount the live webcam/audio/TTS interview studio and return raw JSON submission trigger if fired."""
    data: Dict[str, Any] = {
        "question_id": question_id,
        "index": index,
        "total": total,
        "category": category,
        "difficulty": difficulty,
        "prompt": prompt,
    }
    result = _INTERVIEW_BOOTH(
        data=data,
        key=key,
        on_submission_change=lambda: None,
    )
    return getattr(result, "submission", None)
