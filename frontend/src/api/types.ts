// Short names for the API types. They are GENERATED from the API's OpenAPI schema (npm run gen:api),
// so if the API changes its responses, the type check fails here instead of the page breaking quietly.
import type { components } from './schema';

type Schemas = components['schemas'];
export type Forecast = Schemas['Forecast'];
export type City = Schemas['City'];
export type CitiesResponse = Schemas['CitiesResponse'];
export type OverviewResponse = Schemas['OverviewResponse'];
export type HistoryResponse = Schemas['HistoryResponse'];
export type PerformanceResponse = Schemas['PerformanceResponse'];
export type HealthResponse = Schemas['HealthResponse'];
export type Reason = Schemas['Reason'];
export type AssistantStatus = Schemas['AssistantStatus'];
export type AssistantAnswer = Schemas['AssistantAnswer'];
