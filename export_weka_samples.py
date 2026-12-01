"""
Script trích xuất các tập dữ liệu mẫu dạng CSV chuẩn cho phần mềm Weka Explorer.
Sử dụng các báo cáo và mẫu dữ liệu sẵn có để tạo nhanh tệp cho Weka.
"""
import os
import pandas as pd

def export_weka_samples():
    os.makedirs("data/weka_samples", exist_ok=True)
    
    cluster_path = "data/processed/product_clusters.csv"
    if os.path.exists(cluster_path):
        df_clusters = pd.read_csv(cluster_path)
        feature_cols = ['AvgDailyDemand', 'ActiveDays', 'AvgUnitPrice', 'DemandStd']
        df_clusters[feature_cols].to_csv("data/weka_samples/weka_clustering_sample.csv", index=False)
        print("Đã tạo: data/weka_samples/weka_clustering_sample.csv")
        
    test_pred_path = "data/model/predictions/test_predictions_sample.csv"
    if os.path.exists(test_pred_path):
        df_test = pd.read_csv(test_pred_path)
        df_test['HasDemand'] = df_test['DailyDemand'].apply(lambda x: 'YES' if x > 0 else 'NO')
        def categorize_demand(x):
            if x == 0: return 'zero'
            elif x <= 5: return 'low'
            elif x <= 20: return 'medium'
            else: return 'high'
        df_test['DemandLevel'] = df_test['DailyDemand'].apply(categorize_demand)
        df_test.to_csv("data/weka_samples/weka_classification_sample.csv", index=False)
        print("Đã tạo: data/weka_samples/weka_classification_sample.csv")

    rules_path = "reports/association_rules.csv"
    if os.path.exists(rules_path):
        df_rules = pd.read_csv(rules_path)
        df_rules.head(50).to_csv("data/weka_samples/weka_rules_sample.csv", index=False)
        print("Đã tạo: data/weka_samples/weka_rules_sample.csv")

    print("\nToàn bộ tệp mẫu Weka đã sẵn sàng trong: data/weka_samples/")

if __name__ == "__main__":
    export_weka_samples()
