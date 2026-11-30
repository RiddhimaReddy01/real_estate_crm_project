import * as Dialog from '@radix-ui/react-dialog';
import { Eye, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { apiGetBlob } from '@/lib/api-client';

export function DocumentPreview({ applicationId, documentId }: {
    applicationId: number;
    documentId: number;
}) {
    const [open, setOpen] = useState(false);
    const [url, setUrl] = useState<string>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        if (!open) return;
        const controller = new AbortController();
        let previewUrl: string | undefined;
        setUrl(undefined);
        setError(undefined);
        apiGetBlob(
            `/api/applications/${applicationId}/documents/${documentId}/preview`,
            { signal: controller.signal },
        ).then((file) => {
            if (controller.signal.aborted) return;
            previewUrl = URL.createObjectURL(file);
            setUrl(previewUrl);
        }).catch((err: unknown) => {
            if (!controller.signal.aborted) {
                setError(err instanceof Error ? err.message : 'Could not open this document.');
            }
        });
        return () => {
            controller.abort();
            if (previewUrl) URL.revokeObjectURL(previewUrl);
        };
    }, [applicationId, documentId, open]);

    return (
        <Dialog.Root open={open} onOpenChange={setOpen}>
            <Dialog.Trigger asChild>
                <button type="button" onClick={(event) => event.stopPropagation()}
                    className="flex items-center gap-1 rounded border border-border px-2 py-1 text-xs hover:bg-muted">
                    <Eye aria-hidden="true" className="h-3.5 w-3.5" /> View
                </button>
            </Dialog.Trigger>
            <Dialog.Portal>
                <Dialog.Overlay className="fixed inset-0 z-50 bg-black/50" />
                <Dialog.Content className="fixed inset-4 z-50 mx-auto flex max-w-5xl flex-col rounded-lg bg-background p-4 shadow-xl" onClick={(event) => event.stopPropagation()}>
                    <div className="mb-3 flex items-center justify-between">
                        <Dialog.Title className="font-semibold">Document preview</Dialog.Title>
                        <Dialog.Close aria-label="Close document preview" className="rounded p-1 hover:bg-muted">
                            <X className="h-5 w-5" />
                        </Dialog.Close>
                    </div>
                    <Dialog.Description className="sr-only">View the uploaded application file.</Dialog.Description>
                    {error ? <p role="alert" className="text-sm text-red-600">{error}</p>
                        : url ? <iframe src={url} title="Uploaded document" className="min-h-0 w-full flex-1 rounded border border-border" />
                        : <p role="status" className="text-sm text-muted-foreground">Loading document…</p>}
                </Dialog.Content>
            </Dialog.Portal>
        </Dialog.Root>
    );
}
