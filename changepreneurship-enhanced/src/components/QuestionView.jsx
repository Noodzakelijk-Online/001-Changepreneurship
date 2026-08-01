import React, { useEffect, useState } from "react";
import { useI18n } from "../contexts/I18nContext.jsx";

export default function QuestionView({ question }) {
  const { t } = useI18n();
  const [answer, setAnswer] = useState("");
  const [status, setStatus] = useState("saved");
  const [retryNonce, setRetryNonce] = useState(0);

  useEffect(() => {
    let active = true;
    const handle = setTimeout(() => {
      setStatus("saving");
      fetch(`/api/answers/${question.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ answer })
      })
        .then((response) => {
          if (!response.ok) throw new Error("Unable to save answer");
          if (active) setStatus("saved");
        })
        .catch(() => {
          if (active) setStatus("error");
        });
    }, 600);
    return () => {
      active = false;
      clearTimeout(handle);
    };
  }, [answer, question.id, retryNonce]);

  const Input = question.type === "textarea" ? "textarea" : "input";

  return (
    <div>
      <label className="block mb-1">{question.prompt}</label>
      <Input
        className="w-full border rounded p-1"
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
      />
      <small className="text-xs" role="status" aria-live="polite">
        {status === "saving" && t('assessment.save.saving')}
        {status === "saved" && t('assessment.save.saved')}
        {status === "error" && <><span>{t('assessment.save.error')}</span>{" "}<button type="button" onClick={() => setRetryNonce((value) => value + 1)} className="underline">{t('assessment.save.retry')}</button></>}
      </small>
    </div>
  );
}
