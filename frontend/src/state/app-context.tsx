import React, { createContext, useContext, useEffect, useState } from "react";
import { ROLE_DEFAULT_ACTORS } from "@/lib/utils";
import type { Role } from "@/types/api";

interface AppContextValue {
  actingRole: Role;
  setActingRole: (role: Role) => void;
  actorName: string;
  setActorName: (name: string) => void;
  activeRunId: string | null;
  setActiveRunId: (runId: string | null) => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

const ROLE_STORAGE_KEY = "nhai_dpr_acting_role";
const RUN_STORAGE_KEY = "nhai_dpr_active_run_id";

function readInitialRole(): Role {
  try {
    const saved = localStorage.getItem(ROLE_STORAGE_KEY);
    if (saved === "analyst" || saved === "principal_expert" || saved === "approver") {
      return saved;
    }
  } catch {
    // ignore storage errors
  }
  return "analyst";
}

function readInitialRunId(): string | null {
  try {
    return localStorage.getItem(RUN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [actingRole, setActingRoleState] = useState<Role>(readInitialRole);
  const [actorName, setActorName] = useState<string>(
    () => ROLE_DEFAULT_ACTORS[readInitialRole()]
  );
  const [activeRunId, setActiveRunIdState] = useState<string | null>(
    readInitialRunId
  );

  const setActingRole = (role: Role) => {
    setActingRoleState(role);
    setActorName(ROLE_DEFAULT_ACTORS[role]);
    try {
      localStorage.setItem(ROLE_STORAGE_KEY, role);
    } catch {
      // ignore
    }
  };

  const setActiveRunId = (runId: string | null) => {
    setActiveRunIdState(runId);
    try {
      if (runId) {
        localStorage.setItem(RUN_STORAGE_KEY, runId);
      } else {
        localStorage.removeItem(RUN_STORAGE_KEY);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    setActorName(ROLE_DEFAULT_ACTORS[actingRole]);
  }, [actingRole]);

  return (
    <AppContext.Provider
      value={{
        actingRole,
        setActingRole,
        actorName,
        setActorName,
        activeRunId,
        setActiveRunId,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useAppContext must be used inside AppProvider");
  }
  return ctx;
}
