"use client";

export default function Spinner({ size = 16 }: { size?: number }) {
  return (
    <span
      aria-label="loading"
      style={{
        width: size,
        height: size,
        borderRadius: "50%",
        border: "2px solid rgba(0,0,0,0.2)",
        borderTopColor: "rgba(0,0,0,0.7)",
        display: "inline-block",
        animation: "spin 0.8s linear infinite",
      }}
    />
  );
}
