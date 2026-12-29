/** A call that did not work, with words the person can be shown. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly run?: string) {
    super(message);
  }
}
