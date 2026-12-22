import createClient from 'openapi-fetch'
import type { components, paths } from './generated/schema.ts'

type UnauthorizedHandler = () => void

let unauthorizedHandler: UnauthorizedHandler | null = null

export function registerUnauthorizedHandler(handler: UnauthorizedHandler | null) {
  unauthorizedHandler = handler
}

export const client = createClient<paths>({ baseUrl: '', credentials: 'include' })

client.use({
  onResponse({ request, response }) {
    if (response.status !== 401) return
    const url = new URL(request.url, 'http://localhost')
    if (request.method === 'POST' && url.pathname === '/api/auth/login') return
    if (request.method === 'POST' && url.pathname === '/api/auth/demo-login') return
    if (request.method === 'GET' && url.pathname === '/api/auth/me') return
    unauthorizedHandler?.()
  },
})

export type { components, paths }

export type CurrentUser = components['schemas']['CurrentUser']
export type DemoAccountOption = components['schemas']['DemoAccountOption']
export type ErrorResponse = components['schemas']['ErrorResponse']
export type CorrectionKind = components['schemas']['CorrectionKind']
export type GoodsReceipt = components['schemas']['GoodsReceipt']
export type GoodsReceiptCorrection = components['schemas']['GoodsReceiptCorrection']
export type GoodsReceiptCorrectionCreate = components['schemas']['GoodsReceiptCorrectionCreate']
export type GoodsReceiptCreate = components['schemas']['GoodsReceiptCreate']
export type GoodsReceiptLine = components['schemas']['GoodsReceiptLine']
export type GoodsReceiptLineInput = components['schemas']['GoodsReceiptLineInput']
export type GoodsReceiptSummary = components['schemas']['GoodsReceiptSummary']
export type InspectionMode = components['schemas']['InspectionMode']
export type HTTPValidationError = components['schemas']['HTTPValidationError']
export type HealthResponse = components['schemas']['HealthResponse']
export type InventoryItem = components['schemas']['InventoryItem']
export type InventoryMovement = components['schemas']['InventoryMovement']
export type MovementType = components['schemas']['MovementType']
export type PrivateNote = components['schemas']['PrivateNote']
export type Product = components['schemas']['Product']
export type ProductCreate = components['schemas']['ProductCreate']
export type ProductUpdate = components['schemas']['ProductUpdate']
export type PurchaseOrder = components['schemas']['PurchaseOrder']
export type PurchaseOrderCreate = components['schemas']['PurchaseOrderCreate']
export type PurchaseOrderLine = components['schemas']['PurchaseOrderLine']
export type PurchaseOrderLineInput = components['schemas']['PurchaseOrderLineInput']
export type PurchaseOrderStatus = components['schemas']['PurchaseOrderStatus']
export type ReceivingMode = components['schemas']['ReceivingMode']
export type RejectionReason = components['schemas']['RejectionReason']
export type ReceivingSettings = components['schemas']['ReceivingSettings']
export type ReceivingSettingsUpdate = components['schemas']['ReceivingSettingsUpdate']
export type ResolvedReceivingMode = components['schemas']['ResolvedReceivingMode']
export type PurchaseOrderSummary = components['schemas']['PurchaseOrderSummary']
export type ShippingMethod = components['schemas']['ShippingMethod']
export type ShippingMethodCreate = components['schemas']['ShippingMethodCreate']
export type ShippingMethodUpdate = components['schemas']['ShippingMethodUpdate']
export type ShippingMode = components['schemas']['ShippingMode']
export type Supplier = components['schemas']['Supplier']
export type SupplierReceivingMode = components['schemas']['SupplierReceivingMode']
export type SupplierCreate = components['schemas']['SupplierCreate']
export type SupplierUpdate = components['schemas']['SupplierUpdate']
export type UserRole = components['schemas']['UserRole']
export type ValidationError = components['schemas']['ValidationError']
export type Warehouse = components['schemas']['Warehouse']
export type ApprovedSupplier = components['schemas']['ApprovedSupplier']
export type ApprovedSupplierCreate = components['schemas']['ApprovedSupplierCreate']
export type ApprovedSupplierUpdate = components['schemas']['ApprovedSupplierUpdate']
export type CertificateStatus = components['schemas']['CertificateStatus']
export type ChangeDecision = components['schemas']['ChangeDecision']
export type ChangeField = components['schemas']['ChangeField']
export type ChangeRequest = components['schemas']['ChangeRequest']
export type ChangeRequestCreate = components['schemas']['ChangeRequestCreate']
export type ChangeRequestStatus = components['schemas']['ChangeRequestStatus']
export type Nonconformance = components['schemas']['Nonconformance']
export type NonconformanceResponse = components['schemas']['NonconformanceResponse']
export type NonconformanceStatus = components['schemas']['NonconformanceStatus']
export type PromiseConfirmation = components['schemas']['PromiseConfirmation']
export type PromiseStatus = components['schemas']['PromiseStatus']
export type Shipment = components['schemas']['Shipment']
export type ShipmentCreate = components['schemas']['ShipmentCreate']
export type ShipmentStatus = components['schemas']['ShipmentStatus']
export type ShipmentSummary = components['schemas']['ShipmentSummary']
export type SupplierCertificate = components['schemas']['SupplierCertificate']
export type SupplierCertificateCreate = components['schemas']['SupplierCertificateCreate']
export type SupplierCertificateUpdate = components['schemas']['SupplierCertificateUpdate']
export type PublicKeyStatus = components['schemas']['PublicKeyStatus']
export type PublicKeyUsage = components['schemas']['PublicKeyUsage']
export type SupplierPublicKey = components['schemas']['SupplierPublicKey']
export type EtaSource = components['schemas']['EtaSource']
export type LeadTime = components['schemas']['LeadTime']
export type LeadTimeDistribution = components['schemas']['LeadTimeDistribution']
export type LeadTimeSource = components['schemas']['LeadTimeSource']
export type LeadTimeUpsert = components['schemas']['LeadTimeUpsert']
export type OnTimeTrend = components['schemas']['OnTimeTrend']
export type OpenPoAging = components['schemas']['OpenPoAging']
export type Scorecard = components['schemas']['Scorecard']
export type SpendGroupBy = components['schemas']['SpendGroupBy']
export type SpendReport = components['schemas']['SpendReport']
export type SupplierComparison = components['schemas']['SupplierComparison']
