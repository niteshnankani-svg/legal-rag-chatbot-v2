type CitationChipProps = {
  label: string;
  active: boolean;
  onSelect: () => void;
};

export function CitationChip({ label, active, onSelect }: CitationChipProps) {
  return (
    <button
      type="button"
      className={`mx-0.5 inline-flex min-h-7 items-center rounded-full px-2 py-0.5 align-baseline text-sm font-semibold leading-none ${
        active
          ? "bg-[#1e3a8a] text-white"
          : "bg-blue-50 text-[#1e3a8a] ring-1 ring-blue-200 hover:bg-blue-100"
      }`}
      aria-pressed={active}
      aria-label={`Citation ${label}. Show this source.`}
      onClick={onSelect}
    >
      {label}
    </button>
  );
}
