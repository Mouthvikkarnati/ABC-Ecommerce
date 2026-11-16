export const formatMoney = (value) => `$${Number(value ?? 0).toFixed(2)}`;
export const formatDateTime = (value) => value ? new Date(value).toLocaleString() : "—";
