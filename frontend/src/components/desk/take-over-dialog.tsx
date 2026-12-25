"use client";

import { useState } from "react";

import { FIELD } from "@/components/desk/states";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";

const REASONS = [
  "Customer asked for a person",
  "The agent misunderstood",
  "Customer is upset",
  "TMS update needs checking",
];

export function TakeOverDialog({
  open,
  onOpenChange,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (reason: string) => Promise<boolean>;
}) {
  const [reason, setReason] = useState(REASONS[0]);
  const [other, setOther] = useState("");
  const [busy, setBusy] = useState(false);
  const chosen = reason === "other" ? other.trim() : reason;
  const confirm = async () => {
    setBusy(true);
    const worked = await onConfirm(chosen);
    setBusy(false);
    if (worked) onOpenChange(false);
  };
  return (
    <Modal
      open={open}
      onOpenChange={onOpenChange}
      title="Take over this conversation?"
      description="The agent stops replying and makes no TMS updates until you hand it back."
      footer={
        <>
          <Button variant="outline" size="lg" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button size="lg" className="px-3" disabled={busy || !chosen} onClick={confirm}>
            Take over
          </Button>
        </>
      }
    >
      <fieldset className="px-5 py-4 text-sm">
        <legend className="float-left mb-1 w-full font-medium">Reason, kept in the timeline</legend>
        {[...REASONS, "other"].map((option) => (
          <label key={option} className="flex min-h-9 w-full items-center gap-2.5">
            <input
              type="radio"
              name="reason"
              className="size-4 accent-primary"
              checked={reason === option}
              onChange={() => setReason(option)}
            />
            {option === "other" ? "Something else" : option}
          </label>
        ))}
        {reason === "other" ? (
          <input
            aria-label="Your reason"
            maxLength={200}
            className={`${FIELD} mt-1 w-full`}
            value={other}
            onChange={(event) => setOther(event.target.value)}
          />
        ) : null}
      </fieldset>
    </Modal>
  );
}
