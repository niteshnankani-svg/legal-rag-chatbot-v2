type CitationChipProps = {
  label: string;
  active: boolean;
  onSelect: () => void;
};

export function CitationChip({ label, active, onSelect }: CitationChipProps) {
  return (
    <button
      type="button"
      className={`mx-0.5 inline-flex min-h-7 cursor-pointer items-center rounded-full px-2.5 py-0.5 align-baseline text-[0.8125rem] font-semibold leading-none transition-colors ${
        active
          ? "bg-brand text-white ring-2 ring-saffron ring-offset-1"
          : "bg-indigo-50 text-brand ring-1 ring-indigo-200 hover:bg-indigo-100 hover:ring-brand"
      }`}
      aria-pressed={active}
      aria-label={`Citation ${label}. Show this source.`}
      onClick={onSelect}
    >
      {label}
    </button>
  );
}
