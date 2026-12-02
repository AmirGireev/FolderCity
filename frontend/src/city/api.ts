// Asks the backend to turn a scan result into a city layout.
import { API_URL, errorDetail } from "../backend";
import { encodeScan } from "../scan/encode";
import type { CityModel } from "../types/cityModel";
import type { ScanResult } from "../types/scan";

export async function fetchCity(scan: ScanResult): Promise<CityModel> {
  const response = await fetch(`${API_URL}/city`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: encodeScan(scan),
  });
  if (!response.ok) throw new Error(await errorDetail(response, `City layout failed (${response.status}).`));
  return (await response.json()) as CityModel;
}
