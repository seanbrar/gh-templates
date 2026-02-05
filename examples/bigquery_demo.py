from google.cloud import bigquery

def query_stackoverflow() -> None:
    """
    Queries the public StackOverflow dataset in BigQuery to find the top 10 most viewed
    questions with 'google-bigquery' tag.
    """
    try:
        # Construct a BigQuery client object.
        client = bigquery.Client(project='gh-templates-pull-release')
        
        query = """
            SELECT
              CONCAT(
                'https://stackoverflow.com/questions/',
                CAST(id as STRING)) as url,
              view_count
            FROM `bigquery-public-data.stackoverflow.posts_questions`
            WHERE tags like '%google-bigquery%'
            ORDER BY view_count DESC
            LIMIT 10
        """
        
        print("Running query...")
        results = client.query_and_wait(query)  # Make an API request.

        print("Results:")
        for row in results:
            print("{} : {} views".format(row.url, row.view_count))
            
    except Exception as e:
        print(f"An error occurred: {e}")
        print("\nTroubleshooting tips:")
        print("1. Ensure you have authenticated with gcloud: `gcloud auth application-default login`")
        print("2. Ensure you have set a project: `gcloud config set project YOUR_PROJECT_ID`")
        print("3. If running in a new shell, ensure your environment variables are set.")

if __name__ == "__main__":
    query_stackoverflow()
