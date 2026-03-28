import type { ModelProfile } from '../types';

type TopBarProps = {
  title: string;
  onTitleChange: (value: string) => void;
  documentId: number;
  models: ModelProfile[];
  modelKey: string;
  onModelChange: (value: string) => void;
  peerLabel: string;
  isConnected: boolean;
  contextUtilization: number;
  documentTokens: number;
  retrievedTokens: number;
  contextWindow: number;
  modelAvailable: boolean;
  resolvedModel: string | null;
  onCopyShareLink: () => void;
};

export function TopBar(props: TopBarProps) {
  const utilizationPercent = Math.round(props.contextUtilization * 100);

  return (
    <header className="topbar">
      <div className="topbar__identity">
        <span className={`status-dot ${props.isConnected ? 'is-live' : ''}`} />
        <div>
          <p className="eyebrow">Loomin-Docs workspace</p>
          <input
            className="title-input"
            value={props.title}
            onChange={(event) => props.onTitleChange(event.target.value)}
          />
        </div>
      </div>

      <div className="topbar__controls">
        <div className="token-meter">
          <div className="token-meter__header">
            <span>Context load</span>
            <strong>{utilizationPercent}%</strong>
          </div>
          <div className="token-meter__bar">
            <span style={{ width: `${Math.min(utilizationPercent, 100)}%` }} />
          </div>
          <div className="token-meter__stats">
            <span>{props.documentTokens} doc</span>
            <span>{props.retrievedTokens} retrieved</span>
            <span>{props.contextWindow} window</span>
          </div>
        </div>

        <label className="model-select">
          <span>Model</span>
          <select value={props.modelKey} onChange={(event) => props.onModelChange(event.target.value)}>
            {props.models.map((model) => (
              <option key={model.key} value={model.key}>
                {model.display_name}
              </option>
            ))}
          </select>
          <small className={`model-select__hint ${props.modelAvailable ? 'is-ready' : 'is-warning'}`}>
            {props.modelAvailable
              ? `Using ${props.resolvedModel ?? 'local alias'}`
              : 'Model not available in Ollama'}
          </small>
        </label>

        <div className="session-pill">{props.peerLabel}</div>
        <button type="button" className="share-pill" onClick={props.onCopyShareLink}>
          Share doc #{props.documentId}
        </button>
      </div>
    </header>
  );
}
