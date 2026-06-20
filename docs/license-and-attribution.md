# Dataset License and Attribution

## Sources Reviewed

- Hugging Face mirror: https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation
- Pinned Hugging Face API revision: https://huggingface.co/api/datasets/ManikaSaini/zomato-restaurant-recommendation
- Upstream Kaggle dataset: https://www.kaggle.com/datasets/himanshupoddar/zomato-bangalore-restaurants

## Findings

The Hugging Face repository provides the CSV but no dataset card or explicit license tag. The upstream Kaggle metadata labels the license as **“Data files © Original Authors.”** Its acknowledgement states that the data was scraped for educational purposes, that the uploader does not claim copyright, and that copyrights are owned by Zomato Media Pvt. Ltd.

The upstream description says the data was accurate through March 15, 2019.

## Project Policy

- The dataset may be used only for local educational development and evaluation in this project unless further permission is obtained.
- Do not redistribute the raw CSV or publish it in source control, packages, containers, public artifacts, or hosted downloads.
- Do not treat the dataset as approved for commercial use.
- Do not imply affiliation with or endorsement by Zomato.
- Attribute the upstream Kaggle creator and identify Zomato as the original data owner when presenting derived analysis.
- Any public deployment must obtain a legal/licensing review and determine whether derived serving artifacts may be hosted.
- The application must disclose that the records are historical and may not reflect current restaurants, pricing, ratings, or amenities.

## Suitability Decision

The source passes the Phase 1 suitability gate for a local educational prototype with the restrictions above. It does not pass an unrestricted redistribution or commercial-production gate. That decision must be revisited before public deployment.

