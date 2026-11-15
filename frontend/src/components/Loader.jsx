export default function Loader({ label = "Loading..." }) {
  return <div role="status" aria-live="polite" className="shopping-loader"><span className="shopping-spinner" aria-hidden="true" />{label}</div>;
}
