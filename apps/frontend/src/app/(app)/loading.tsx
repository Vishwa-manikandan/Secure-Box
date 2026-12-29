export default function Loading() {
  return (
    <div role="status" aria-label="Loading" className="animate-pulse space-y-3">
      <div className="mb-5 h-11 w-64 rounded-full bg-fill" />
      <div className="card h-56" />
      <div className="card h-72" />
    </div>
  );
}
