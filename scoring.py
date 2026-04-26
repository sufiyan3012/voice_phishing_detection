def _bucket(prob: float) -> str:
    # Pure probability bucket
    if prob < 0.25:
        return "Low"
    if prob < 0.50:
        return "Medium"
    if prob < 0.80:
        return "High"
    return "Critical"


def compute_risk_and_findings(
    analysis_type: str,
    probability: float,
    prediction: str,
    features: dict,
    text_input: str | None = None
) -> tuple[str, list[dict]]:
    """
    Combine ML probability + forensics/heuristics into risk level and findings list.
    """
    findings = []
    base = _bucket(float(probability))

    # Add explainable signals
    if analysis_type == "audio":
        duration = float(features.get("duration_sec", 0.0))
        clip = float(features.get("clipping_ratio", 0.0))
        silence = float(features.get("silence_ratio", 0.0))
        zcr = float(features.get("zcr", 0.0))
        centroid = float(features.get("spectral_centroid", 0.0))

        if duration < 10:
            findings.append({"type": "Audio", "severity": "Medium", "msg": "Very short call sample (harder to verify speaker identity)."})
        if clip > 0.02:
            findings.append({"type": "Audio", "severity": "High", "msg": "Audio clipping detected (possible re-recording/over-compression)."})
        if silence > 0.55:
            findings.append({"type": "Audio", "severity": "Medium", "msg": "High silence ratio (possible splicing or poor call quality)."})
        if zcr > 0.15:
            findings.append({"type": "Audio", "severity": "Medium", "msg": "High zero-crossing rate (noisy/harsh signal)."})
        if centroid > 3500:
            findings.append({"type": "Audio", "severity": "Low", "msg": "High spectral centroid (bright/harsh tone; may indicate compression artifacts)."})
    else:
        # Text signals (already in features)
        urgency = float(features.get("urgency", 0.0))
        credentials = float(features.get("credentials", 0.0))
        authority = float(features.get("authority", 0.0))
        threat = float(features.get("threat", 0.0))
        link_mention = float(features.get("link_mention", 0.0))

        if urgency > 0.6:
            findings.append({"type": "Transcript", "severity": "Medium", "msg": "Urgency / pressure language detected."})
        if credentials > 0.5:
            findings.append({"type": "Transcript", "severity": "High", "msg": "Requests for OTP/password/PIN-like information detected."})
        if authority > 0.5:
            findings.append({"type": "Transcript", "severity": "Medium", "msg": "Authority impersonation signals detected (support/police/government)."})
        if threat > 0.5:
            findings.append({"type": "Transcript", "severity": "High", "msg": "Threat / intimidation language detected."})
        if link_mention > 0.4:
            findings.append({"type": "Transcript", "severity": "High", "msg": "Link/download/install mention detected (common in voice-led scams)."})
        if text_input and len(text_input) < 25:
            findings.append({"type": "Transcript", "severity": "Low", "msg": "Very short transcript; less evidence available."})

    # Escalate risk based on high-severity findings
    high_hits = sum(1 for f in findings if f.get("severity") == "High")
    if base in ("Low", "Medium") and high_hits >= 1:
        base = "High"
    if base == "High" and high_hits >= 2:
        base = "Critical"

    # If model says benign but findings scream phishing, nudge upward
    if prediction == "Benign" and high_hits >= 2:
        base = "High"

    if not findings:
        findings.append({"type": "System", "severity": "Low", "msg": "No strong phishing indicators detected from available evidence."})

    return base, findings