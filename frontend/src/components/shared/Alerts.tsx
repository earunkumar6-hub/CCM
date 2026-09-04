export function ErrorAlert({ message }: { message: string }) {
  return <div className="alert error">{message}</div>;
}

export function SuccessAlert({ message }: { message: string }) {
  return <div className="alert success">{message}</div>;
}

export function InfoAlert({ message }: { message: string }) {
  return <div className="alert info">{message}</div>;
}
