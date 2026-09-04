const STEP_NAMES = [
  "Master Data",
  "Template PDF",
  "Data Validation",
  "Mapping",
  "Business Rules",
  "Composition Config",
  "Execute",
  "QA Review",
];

interface Props {
  currentStep: number;
  maxUnlockedStep: number;
  onSelect: (step: number) => void;
}

export default function StepIndicator({ currentStep, maxUnlockedStep, onSelect }: Props) {
  return (
    <div className="step-indicator">
      {STEP_NAMES.map((name, idx) => {
        const step = idx + 1;
        const isActive = step === currentStep;
        const isDone = step < currentStep;
        const isUnlocked = step <= maxUnlockedStep;
        return (
          <div
            key={step}
            className={`step-pill${isActive ? " active" : ""}${isDone ? " done" : ""}`}
            style={{ opacity: isUnlocked ? 1 : 0.5, cursor: isUnlocked ? "pointer" : "not-allowed" }}
            onClick={() => isUnlocked && onSelect(step)}
          >
            {step}. {name}
          </div>
        );
      })}
    </div>
  );
}
