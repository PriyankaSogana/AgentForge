import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { deleteItem, listItems, saveItem, type ItemInput, type ItemKind } from "@/api/workspace";
import { useAuth } from "@/auth/AuthProvider";

/** List, edit and delete state shared by the Knowledge, Memory and Workflows pages. */
export function useItems(kind: ItemKind) {
  const { user } = useAuth();
  const client = useQueryClient();
  const queryKey = ["workspace", user?.email, kind];
  const list = useQuery({ queryKey, queryFn: () => listItems(kind) });
  // null = closed, "new" = creating, otherwise the id being edited
  const [editing, setEditing] = useState<string | null>(null);
  const refresh = () => client.invalidateQueries({ queryKey });
  const save = useMutation({
    mutationFn: (data: ItemInput) => saveItem(kind, data, editing === "new" ? undefined : editing!),
    onSuccess: () => { setEditing(null); return refresh(); },
  });
  const remove = useMutation({ mutationFn: (id: string) => deleteItem(kind, id), onSuccess: refresh });

  function open(id: string | null) { save.reset(); setEditing(id); }
  function confirmRemove(id: string, label: string) {
    if (window.confirm(`Delete "${label}"? This cannot be undone.`)) remove.mutate(id);
  }

  return { list, editing, open, save, remove, confirmRemove };
}
