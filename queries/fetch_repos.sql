SELECT DISTINCT 
  repo_name, 
  path 
FROM 
  `bigquery-public-data.github_repos.files`
WHERE 
  path LIKE '%.md'
  AND STRPOS(LOWER(path), 'pull_request_template') > 0
