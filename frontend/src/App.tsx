import CompositionWorkflow from "./components/CompositionWorkflow";

export default function App() {
  return (
    <div className="app-shell">
      <div className="app-header">
        <h1>AI CCM Composition Prototype</h1>
        <p>AI-native customer communication management composition tool for Banking, Insurance, Healthcare, Telecom, and Utilities.</p>
      </div>
      <CompositionWorkflow />
    </div>
  );
}
