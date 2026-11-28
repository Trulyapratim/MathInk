# Gemini 503 retry handling

Gemini 503 `UNAVAILABLE` with a high-demand/overloaded message is a transient service-capacity failure, not evidence that the API key is invalid. The planner now retries these errors up to four total attempts with exponential waits of 2, 4, and 8 seconds.

The planner deliberately does not automatically retry 401/403 authentication or access failures, 400 invalid requests, or 429 quota/rate-limit errors. Those need different action (check the key/project/model access, fix the request, or inspect the AI Studio rate-limit dashboard).

If all four 503 attempts fail, the exception is reported and the process exits without creating a draft. Re-run the same generation command after a few minutes. The prepared `analysis_bundle.json` is reusable; OCR and transcription do not need to be rerun.
