"use client";

import { useActionState, useEffect, useRef, useState } from "react";

import { askCopilotAction, type CopilotState } from "@/app/actions";
import { IconSpark } from "@/components/icons";
import { Badge } from "@/components/ui";

const INITIAL: CopilotState = { status: "idle", answer: null, message: "" };

const SUGGESTIONS = [
  "Summarize this analysis",
  "What is the trend?",
  "Where are the levels?",
  "What are the risks?",
  "What are the scenarios?",
];

export function AnalysisCopilot({ analysisId }: { analysisId: string }) {
  const [state, action, pending] = useActionState(askCopilotAction, INITIAL);
  const [question, setQuestion] = useState("");
  const [shouldSubmit, setShouldSubmit] = useState(false);
  const formRef = useRef<HTMLFormElement | null>(null);
  const answer = state.status === "success" ? state.answer : null;

  useEffect(() => {
    if (!shouldSubmit) return;
    setShouldSubmit(false);
    formRef.current?.requestSubmit();
  }, [shouldSubmit]);

  return (
    <section className="card copilot-card" aria-labelledby="copilot-heading">
      <div className="card-head">
        <IconSpark size={14} />
        <h2 id="copilot-heading">Evidence copilot</h2>
        <span className="label">Scoped to this stored analysis</span>
        <div className="grow" />
        <Badge tone="warn">No model call</Badge>
      </div>
      <div className="card-body copilot-body">
        <p className="copilot-intro">
          Ask about the facts in this report. Answers quote the deterministic sections and cite only
          evidence ids stored with this version. The copilot does not answer general market questions,
          give advice, or produce a target or probability.
        </p>

        <div className="copilot-suggestions" aria-label="Suggested questions">
          {SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="chip"
              disabled={pending}
              onClick={() => {
                setQuestion(suggestion);
                setShouldSubmit(true);
              }}
            >
              {suggestion}
            </button>
          ))}
        </div>

        <form ref={formRef} action={action} className="copilot-form">
          <input type="hidden" name="analysisId" value={analysisId} />
          <label className="field-label" htmlFor="copilot-question">Question</label>
          <textarea
            id="copilot-question"
            name="question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about the trend, levels, momentum, scenarios, or risks."
            minLength={3}
            maxLength={300}
            rows={3}
            required
          />
          <div className="copilot-actions">
            <span className="field-note">{question.length}/300 · synthetic evidence only</span>
            <div className="grow" />
            <button type="submit" className="btn btn-primary" disabled={pending}>
              {pending ? "Reading report..." : "Ask copilot"}
            </button>
          </div>
        </form>

        {state.status === "error" ? (
          <p className="form-error" role="alert">{state.message}</p>
        ) : null}

        <div aria-live="polite">
          {answer ? (
            <article className="copilot-answer" aria-labelledby="copilot-answer-heading">
              <div className="copilot-answer-head">
                <h3 id="copilot-answer-heading">{answer.intent.replaceAll("_", " ")}</h3>
                <Badge tone={answer.intent === "out_of_scope" ? "warn" : "up"}>
                  {answer.intent === "out_of_scope" ? "Scoped refusal" : "Grounded"}
                </Badge>
                <span className="badge">{answer.mode}</span>
              </div>
              <p>{answer.answer}</p>
              {answer.evidenceIds.length > 0 ? (
                <div className="evidence" aria-label="Copilot evidence citations">
                  {answer.evidenceIds.map((evidenceId) => (
                    <a key={evidenceId} href={`#${evidenceId}`} className="ev">{evidenceId}</a>
                  ))}
                </div>
              ) : null}
              {answer.limitations.length > 0 ? (
                <ul className="copilot-limitations">
                  {answer.limitations.map((item) => <li key={item}>{item}</li>)}
                </ul>
              ) : null}
              <p className="copilot-disclaimer">{answer.disclaimer}</p>
            </article>
          ) : null}
        </div>
      </div>
    </section>
  );
}
