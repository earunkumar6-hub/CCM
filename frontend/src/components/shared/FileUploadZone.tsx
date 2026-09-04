import { useRef, useState } from "react";

interface Props {
  accept?: string;
  label: string;
  onFileSelected: (file: File) => void;
  selectedFileName?: string | null;
}

export default function FileUploadZone({ accept, label, onFileSelected, selectedFileName }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);

  return (
    <div
      className={`dropzone${dragActive ? " drag-active" : ""}`}
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
      onDragLeave={() => setDragActive(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragActive(false);
        const file = e.dataTransfer.files?.[0];
        if (file) onFileSelected(file);
      }}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        style={{ display: "none" }}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onFileSelected(file);
        }}
      />
      {selectedFileName ? (
        <div>
          <strong>{selectedFileName}</strong>
          <div className="muted">Click or drop to replace</div>
        </div>
      ) : (
        <div>{label}</div>
      )}
    </div>
  );
}
