"use client";
import { useRef, useState, type FormEvent } from 'react';
import { addRepository, startScan } from '@/lib/api';
import { Button } from './ui/Button';

export const AddRepository = ({ onAdded }: { onAdded: (id: number) => void }) => {
  const dialog = useRef<HTMLDialogElement>(null);
  const [path, setPath] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { id } = await addRepository(path);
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
      <Button onClick={() => dialog.current?.showModal()}>Add repository</Button>
      <dialog
        ref={dialog}
        aria-labelledby="add-title"
        className="m-auto w-[min(480px,calc(100vw-32px))] rounded-[24px] bg-card p-6 text-foreground backdrop:bg-[#0b0c14]/40"
      >
        <form onSubmit={submit}>
          <h2 id="add-title" className="text-xl font-semibold tracking-tight">Add repository</h2>
          <label htmlFor="add-path" className="block mt-4 mb-1.5 text-sm font-medium">Folder path</label>
          <input
            id="add-path"
            required
            autoComplete="off"
            spellCheck={false}
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="/home/you/code/payments-api"
            aria-describedby="add-help"
            aria-invalid={error !== null}
            className="w-full h-11 px-3.5 rounded-xl border border-border bg-background placeholder:text-muted-foreground"
          />
          <p id="add-help" className="mt-2 text-sm text-muted-foreground">
            Use the full path on the computer that runs the backend. Securebox reads the files and never runs them.
          </p>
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
