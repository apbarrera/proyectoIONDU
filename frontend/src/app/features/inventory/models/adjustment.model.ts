export interface StockAdjustment {
  id: number;
  productId: number;
  productName: string;
  previousStock: number;
  newStock: number;
  quantityDelta: number;
  reason: string;
  date: string;
  createdBy: string;
}
