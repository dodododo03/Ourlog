import { Component, type ReactNode } from "react";

export default class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="plain"><main className="state" role="alert">
        <h1>화면을 그리지 못했어요.</h1>
        <p>새로고침해도 계속되면 잠시 후 다시 열어 주세요.</p>
        <button type="button" className="main-action" onClick={() => window.location.reload()}>새로고침</button>
      </main></div>
    );
  }
}
