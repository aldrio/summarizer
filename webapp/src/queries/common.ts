export interface PublicError {
  error: string;
  code?: string | null;
}

/** An error the API explained */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly code?: string | null
  ) {
    super(message);
  }
}

export function isPublicError(error: unknown): error is PublicError {
  if (typeof error !== "object" || error === null) {
    return false;
  }
  if (!("error" in error)) {
    return false;
  }

  return typeof error.error === "string";
}

export async function getResponseData<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let errorMessage = response.statusText;
    let code: string | null | undefined;
    try {
      const data = await response.json();
      if (isPublicError(data)) {
        errorMessage = data.error;
        code = data.code;
      }
    } catch (error) {
      // ignore
    }
    throw new ApiError(errorMessage, code);
  }

  return response.json();
}

export async function apiFetch<T>(
  endpoint: string,
  init?: RequestInit
): Promise<T> {
  let response;
  try {
    response = await fetch(`${import.meta.env.VITE_API_URL}/${endpoint}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      throw new Error("The server took too long. Please try again.");
    }
    throw new Error("Couldn't reach the server. Please try again in a minute.");
  }
  return getResponseData<T>(response);
}

// The API runs on a free Render plan that goes to sleep after 15 idle minutes
const AWAKE_FOR = 10 * 60_000;
const WAKE_TIMEOUT = 4 * 60_000;
const WAKE_RETRY_DELAY = 3_000;

let lastAwake: number | null = null;
let waking: Promise<void> | null = null;

async function wakeApi() {
  const deadline = Date.now() + WAKE_TIMEOUT;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`${import.meta.env.VITE_API_URL}/healthz`, {
        signal: AbortSignal.timeout(deadline - Date.now()),
      });
      if (response.ok) {
        lastAwake = Date.now();
        return;
      }
    } catch (error) {
      // still asleep
    }
    await new Promise((resolve) => setTimeout(resolve, WAKE_RETRY_DELAY));
  }
  throw new Error("The server didn't wake up. Please try again in a minute.");
}

/**
 * Resolves once the API answers, waking it up if it's asleep
 */
export function waitForApi(): Promise<void> {
  if (lastAwake !== null && Date.now() - lastAwake < AWAKE_FOR) {
    return Promise.resolve();
  }
  waking ??= wakeApi().finally(() => {
    waking = null;
  });
  return waking;
}
