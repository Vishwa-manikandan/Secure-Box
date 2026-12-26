"use client";
import { useRef, useState, type FormEvent } from 'react';
import { addRepository, fetchGitHubRepositories, startScan, type Source } from '@/lib/api';
import { Button } from './ui/Button';

const SOURCES: Record<Source, { name: string; label: string; placeholder: string; help: string }> = {
  github: {
    name: 'GitHub',
    label: 'Repository',
    placeholder: 'owner/name or github.com address',
    help: 'Securebox scans the latest commit on the default branch. Private repositories need a GITHUB_TOKEN in the backend’s .env file.',
  },
  local: {
    name: 'This computer',
    label: 'Folder path',
    placeholder: '/home/you/code/payments-api',
    help: 'Use the full path on the computer that runs the backend. Securebox reads the files and never runs them.',
  },
};

export const AddRepository = ({ onAdded }: { onAdded: (id: number) => void }) => {
  const dialog = useRef<HTMLDialogElement>(null);
  const [source, setSource] = useState<Source>('github');
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [path, setPath] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const { label, placeholder, help } = SOURCES[source];

  const open = () => {
    dialog.current?.showModal();
    // Suggestions are a convenience; typing a name works without them.
    fetchGitHubRepositories().then(setSuggestions, () => {});
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { id } = await addRepository(source, path);
      await startScan(id);
      dialog.current?.close();
      setPath('');
      onAdded(id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Button onClick={open}>Add repository</Button>
      <dialog
        ref={dialog}
        aria-labelledby="add-title"
        className="m-auto w-[min(480px,calc(100vw-32px))] rounded-[24px] bg-card p-6 text-foreground backdrop:bg-[#0b0c14]/40"
      >
        <form onSubmit={submit}>
          <h2 id="add-title" className="text-xl font-semibold tracking-tight">Add repository</h2>
          <fieldset className="mt-4 grid grid-cols-2 gap-1 rounded-full bg-muted p-1">
            <legend className="sr-only">Where is the repository?</legend>
            {(Object.keys(SOURCES) as Source[]).map((key) => (
              <label
                key={key}
                className="h-9 grid place-items-center rounded-full text-sm font-medium cursor-pointer has-checked:bg-card has-focus-visible:outline-3 has-focus-visible:outline-ring"
              >
                <input
                  type="radio"
                  name="source"
                  className="sr-only"
                  checked={source === key}
                  onChange={() => {
                    setSource(key);
                    setPath('');
                    setError(null);
                  }}
                />
                {SOURCES[key].name}
              </label>
            ))}
          </fieldset>
          <label htmlFor="add-path" className="block mt-4 mb-1.5 text-sm font-medium">{label}</label>
          <input
            id="add-path"
            required
            autoComplete="off"
            spellCheck={false}
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder={placeholder}
            list={source === 'github' ? 'add-suggestions' : undefined}
            aria-describedby="add-help"
            aria-invalid={error !== null}
            className="w-full h-11 px-3.5 rounded-xl border border-border bg-background placeholder:text-muted-foreground"
          />
          <p id="add-help" className="mt-2 text-sm text-muted-foreground">
            {help}
          </p>
          <datalist id="add-suggestions">
            {suggestions.map((name) => <option key={name} value={name} />)}
          </datalist>
          <p role="alert" className="mt-2 text-sm text-[#b02a0c] empty:hidden">{error}</p>
          <div className="mt-6 flex justify-end gap-2">
            <Button quiet onClick={() => dialog.current?.close()}>Cancel</Button>
            <Button type="submit" disabled={busy}>{busy ? 'Adding' : 'Add and scan'}</Button>
          </div>
        </form>
      </dialog>
    </>
  );
};
