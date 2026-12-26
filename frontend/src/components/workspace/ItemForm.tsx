import { useState } from "react";
import type { FormEvent } from "react";
import type { ItemInput } from "@/api/workspace";
import { cardClass, ghostButton, inputClass, primaryButton } from "./shared";

interface Props {
  initial?: ItemInput;
  withSteps?: boolean;
  saving: boolean;
  error?: string;
  onSave: (value: ItemInput) => void;
  onCancel: () => void;
}

export function ItemForm({ initial, withSteps, saving, error, onSave, onCancel }: Props) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [content, setContent] = useState(initial?.content ?? "");
  const [tags, setTags] = useState(initial?.tags.join(", ") ?? "");
  const [steps, setSteps] = useState(initial?.steps.length ? initial.steps : [""]);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave({
      title,
      content,
      tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      steps: withSteps ? steps.map((s) => s.trim()).filter(Boolean) : [],
    });
  }

  return (
    <form onSubmit={submit} className={`${cardClass} flex flex-col gap-3`}>
      <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Title" aria-label="Title" className={inputClass} />
      <textarea rows={withSteps ? 2 : 6} maxLength={50000} value={content} onChange={(e) => setContent(e.target.value)} placeholder={withSteps ? "Description (optional)" : "Content"} aria-label="Content" className={inputClass} />
      {withSteps && steps.map((step, i) => (
        <div key={i} className="flex items-start gap-2">
          <span className="pt-2 text-xs text-muted-foreground">{i + 1}.</span>
          <textarea required rows={2} maxLength={2000} value={step} onChange={(e) => setSteps(steps.map((s, j) => (j === i ? e.target.value : s)))} placeholder="What should the agent do in this step?" aria-label={`Step ${i + 1}`} className={inputClass} />
          {steps.length > 1 && <button type="button" className={ghostButton} onClick={() => setSteps(steps.filter((_, j) => j !== i))}>Remove</button>}
        </div>
      ))}
      {withSteps && steps.length < 10 && <button type="button" className={`self-start ${ghostButton}`} onClick={() => setSteps([...steps, ""])}>Add step</button>}
      <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="Tags, comma separated" aria-label="Tags" className={inputClass} />
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <div className="flex justify-end gap-2">
        <button type="button" className={ghostButton} onClick={onCancel}>Cancel</button>
        <button type="submit" className={primaryButton} disabled={saving}>{saving ? "Saving…" : "Save"}</button>
      </div>
    </form>
  );
}
