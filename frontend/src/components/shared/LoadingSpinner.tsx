export default function LoadingSpinner({ label }: { label?: string }) {
  return (
    <span>
      <span className="spinner" />
      {label ?? "Loading..."}
    </span>
  );
}
