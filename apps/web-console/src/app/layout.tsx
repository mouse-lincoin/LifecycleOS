export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body style={{ fontFamily: "system-ui, sans-serif", margin: 0, background: "#f6f8fb" }}>
        <header style={{ background: "#0f172a", color: "white", padding: "1rem 1.5rem" }}>
          <strong>LifecycleOS Console</strong>
          <span style={{ marginLeft: "1rem", opacity: 0.8 }}>Sprint 0</span>
        </header>
        <main style={{ padding: "1.5rem" }}>{children}</main>
      </body>
    </html>
  );
}
