export const CODE_MINUTES: number;
export const ERRORS: Record<string, string>;
export const NOTICES: Set<string>;
export function errorMessage(code: string | null | undefined): string | null;
