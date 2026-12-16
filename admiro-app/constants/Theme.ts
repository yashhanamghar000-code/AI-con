export const Theme = {
  ink: '#14261C',
  ink2: '#1F3A2B',
  ink3: '#2E5240',
  paper: '#F6F0E3',
  paper2: '#EFE9D8',
  line: '#D6D2BC',
  muted: '#3B4F42',
  mutedDark: '#B9CDB8',
  volt: '#F2C94C',
  voltDark: '#E0B531',
  iris: '#5E7F4A',
  irisLight: '#DDE9CC',
  mint: '#8FBF7A',
  mintLight: '#E1EFD6',
  sky: '#C9DDB4',
  skyLight: '#EAF2DE',
  coral: '#F0A98A',
  coralLight: '#FBE3D6',
  white: '#FFFFFF',
};

export type Tier = 'reach' | 'match' | 'safe' | 'unavailable';

export function tierColors(tier: Tier) {
  if (tier === 'reach') return { bg: Theme.iris, fg: Theme.white, label: 'REACH' };
  if (tier === 'safe') return { bg: Theme.mint, fg: Theme.ink, label: 'SAFE' };
  if (tier === 'unavailable') return { bg: Theme.line, fg: Theme.muted, label: 'PREDICTION UNAVAILABLE' };
  return { bg: Theme.volt, fg: Theme.ink, label: 'MATCH' };
}
