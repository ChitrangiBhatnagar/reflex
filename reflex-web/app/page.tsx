export default function HomePage() {
  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: "1rem",
        padding: "2rem",
      }}
    >
      <p
        style={{
          letterSpacing: "0.2em",
          textTransform: "uppercase",
          color: "#4FD1C5",
          fontSize: "0.75rem",
          margin: 0,
        }}
      >
        Phase 0
      </p>
      <h1
        style={{
          fontFamily: '"Space Grotesk", Inter, sans-serif',
          fontSize: "clamp(2.5rem, 8vw, 4.5rem)",
          margin: 0,
          fontWeight: 600,
        }}
      >
        Reflex
      </h1>
      <p style={{ color: "#7C8AA5", maxWidth: "28rem", textAlign: "center" }}>
        Scaffolding is live. Mesh health probes run at{" "}
        <code style={{ color: "#4FD1C5" }}>/reachability</code> on the API.
      </p>
    </main>
  );
}
