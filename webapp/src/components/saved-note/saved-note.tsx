import { TbBookmark } from "react-icons/tb";

import { cn } from "../../utils/cn";

export interface SavedNoteProps {
  note: string;
  className?: string;
}

/** Tells the user that a summary was saved rather than made just now */
export function SavedNote({ note, className }: SavedNoteProps) {
  return (
    <div
      className={cn(
        "text-slate-500 text-sm flex flex-row gap-2 items-start",
        className
      )}
    >
      <div className="rounded-full bg-primary-300 text-slate-600 p-1">
        <TbBookmark />
      </div>
      <span>{note}</span>
    </div>
  );
}
