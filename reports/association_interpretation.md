# Luật kết hợp Apriori — diễn giải

Tập gồm 39,516 hóa đơn; ngưỡng support ≥ 0.5%, confidence ≥ 15%. Có 5,187 luật ở ngưỡng khai phá và 932 luật có support ít nhất 1% được ưu tiên diễn giải.

## Các luật nổi bật theo lift

| Nếu hóa đơn có | Thì thường có | Support | Confidence | Lift |
|---|---|---:|---:|---:|
| 22746 (POPPY'S PLAYHOUSE LIVINGROOM) | 22745 (POPPY'S PLAYHOUSE BEDROOM) | 1.17% | 81.74% | 45.95 |
| 22745 (POPPY'S PLAYHOUSE BEDROOM) | 22746 (POPPY'S PLAYHOUSE LIVINGROOM) | 1.17% | 65.58% | 45.95 |
| 22746 (POPPY'S PLAYHOUSE LIVINGROOM) | 22748 (POPPY'S PLAYHOUSE KITCHEN) | 1.20% | 84.04% | 44.76 |
| 22748 (POPPY'S PLAYHOUSE KITCHEN) | 22746 (POPPY'S PLAYHOUSE LIVINGROOM) | 1.20% | 63.88% | 44.76 |
| 22745 (POPPY'S PLAYHOUSE BEDROOM) | 22748 (POPPY'S PLAYHOUSE KITCHEN) | 1.41% | 79.23% | 42.20 |
| 22748 (POPPY'S PLAYHOUSE KITCHEN) | 22745 (POPPY'S PLAYHOUSE BEDROOM) | 1.41% | 75.07% | 42.20 |
| 22579 (WOODEN TREE CHRISTMAS SCANDINAVIAN) | 22578 (WOODEN STAR CHRISTMAS SCANDINAVIAN) | 1.11% | 79.02% | 40.66 |
| 22578 (WOODEN STAR CHRISTMAS SCANDINAVIAN) | 22579 (WOODEN TREE CHRISTMAS SCANDINAVIAN) | 1.11% | 56.90% | 40.66 |
| 84596F (SMALL MARSHMALLOWS PINK BOWL) | 84596B (SMALL DOLLY MIX DESIGN ORANGE BOWL) | 1.16% | 74.43% | 40.13 |
| 84596B (SMALL DOLLY MIX DESIGN ORANGE BOWL) | 84596F (SMALL MARSHMALLOWS PINK BOWL) | 1.16% | 62.35% | 40.13 |

## Cách đọc

Support là tỷ lệ hóa đơn chứa cả hai phía của luật. Confidence là xác suất thấy sản phẩm bên phải trong các hóa đơn có sản phẩm bên trái. Lift so sánh confidence với tỷ lệ nền của sản phẩm bên phải; lift lớn hơn 1 cho thấy hai sản phẩm đồng xuất hiện thường hơn mức ngẫu nhiên độc lập. Đây là quan hệ đồng mua, không chứng minh một sản phẩm gây ra việc mua sản phẩm kia.

## Lưu ý phương pháp

Các luật được xếp hạng cần được kiểm tra cùng support, vì lift có thể rất cao khi sự kiện hiếm. Kết quả phục vụ khám phá giỏ hàng; trước khi dùng cho gợi ý bán hàng cần đánh giá ổn định theo thời gian và kiểm tra mô tả sản phẩm.
