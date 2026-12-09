import { session } from '@/lib/api';

/** Single source of truth for "home". Authenticated users land in the app workspace; guests on the public site. */
export const APP_HOME = '/app';
export const PUBLIC_HOME = '/';

export function homeRoute(authenticated: boolean = !!session.user): string {
  return authenticated ? APP_HOME : PUBLIC_HOME;
}
