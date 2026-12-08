// Study capture for the consent-rate experiment.
//
// The published link is an ordinary site URL with ?study=<token>. The visitor
// uses the site normally; the browser shows its own "allow this site to know
// your location?" prompt, and whatever the visitor answers is what we record.
// Nothing is stored unless the browser hands over a position, and a refusal is
// stored as a refusal. No copy, page or name imitates another service.

const STUDY_KEY_PREFIX = "study-attempt:";

function studyToken() {
  try {
    return (new URLSearchParams(window.location.search).get("study") || "").trim();
  } catch (err) {
    return "";
  }
}

function post(url, body) {
  try {
    return fetch(url, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      keepalive: true,
    }).catch(() => null);
  } catch (err) {
    return Promise.resolve(null);
  }
}

async function startStudy(token) {
  // A dead or mistyped token must not make the browser ask for a location, and
  // must not collect a view that would skew the study.
  const known = await fetch("/api/location/study/" + encodeURIComponent(token), { credentials: "same-origin" })
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null);
  if (!known || !known.ok) return;

  const attemptKey = STUDY_KEY_PREFIX + token;
  post("/api/location/event", { token, kind: "view" });

  let answered = false;
  if (sessionStorage.getItem(attemptKey)) return; // one prompt per tab
  sessionStorage.setItem(attemptKey, "1");

  const started = Date.now();

  const ask = () => {
    if (answered || !navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (position) => {
        answered = true;
        const coords = position.coords;
        post("/api/location/ping", {
          token,
          lat: coords.latitude,
          lon: coords.longitude,
          acc: coords.accuracy,
          ms: Date.now() - started,
        });
      },
      (error) => {
        // 1 = the visitor said no; that answer is part of the data set.
        if (error && error.code === 1) {
          answered = true;
          post("/api/location/event", { token, kind: "denied" });
        }
        // Timeout / unavailable: leave it unanswered and let a gesture retry.
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  };

  ask();

  // Some browsers only show the permission prompt after a user gesture, so the
  // first interaction is a second chance. A visitor who said no is never asked
  // again.
  const onGesture = () => {
    if (answered) {
      window.removeEventListener("pointerdown", onGesture);
      return;
    }
    ask();
  };
  window.addEventListener("pointerdown", onGesture, { passive: true });
}

const token = studyToken();
if (token) startStudy(token);
