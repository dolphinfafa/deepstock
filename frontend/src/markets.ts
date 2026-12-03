export const markets = [
  { value: 'US', label: 'US equities' },
  { value: 'CN', label: 'A-shares' },
  { value: 'Both', label: 'Both' },
] as const

export function marketLabel(value: string): string {
  return markets.find((market) => market.value === value)?.label || value
}
