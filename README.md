# Retail Ledger
A UCS531 cloud computing lab. Import a shop's sales export and explore monthly revenue, regional and category sales, order count, average order value, and products ranked by units. The dashboard opens the latest successful import. Use the dataset selector to revisit earlier files and compare monthly order frequency.

## Try the application
On Windows with Python 3.10 or later, double-click **Start dashboard.cmd**. Alternatively run `python pipeline.py orders.csv` followed by `python app.py` and visit http://127.0.0.1:8080. Keep the terminal open. Choose **Import CSV** to replace the report. Runs on a laptop need only Python's standard library.

Use the included fictional sales ledger first. Its seven lines represent six orders. Order A01 contributes 2 × ₹150 + ₹50 = ₹350. All six orders total ₹3,500, giving ₹583.33 per order. Nine notebooks sold. Change A01's notebook quantity from 2 to 3 and import the edited CSV. Revenue should rise to ₹3,650, notebooks to ten, and order count stay at six.

## What each part does
S3 holds the original CSV. EC2 is the rented computer that hosts the app and the batch job. The importer reads the uploaded object, validates the records and stages a working copy in HDFS. The mapper emits each sale amount alongside its month, category and region. Hadoop groups matching keys. The reducer adds the values and counts distinct orders. DynamoDB stores the finished report for the REST service. The dashboard reads GET /api/report. POST /api/import accepts a CSV from the file chooser. IAM gives the EC2 application access to its own input objects and report table. Each successful cloud run publishes both its archived report and the latest report in one DynamoDB transaction.

Locally the program runs the same mapper and reducer using Python sorting and publishes a JSON file. On EC2 it uses Hadoop Streaming with Python tasks, HDFS and the single-host Hadoop job runner. This demonstrates the MapReduce model and a virtual machine. HDFS replication is one. Cross-machine replication, cluster performance and the Java MapReduce API are outside this implementation.

## Data conventions
Use the exact column names in orders.csv. Each row represents a fulfilled order line in INR. Include positive whole quantities and nonnegative prices with up to two decimal places. Dates use YYYY-MM-DD. Use the same date for all lines of one order. Revenue excludes shipping, discounts, tax adjustments and returns. Count each distinct order ID once. Each import is a complete snapshot. Reports are keyed by the SHA-256 fingerprint of the raw CSV. Importing identical bytes updates the same dataset entry. Do not include duplicate line items. Files up to 5 MB can be imported from the browser. This teaching version keeps the entire summary in one DynamoDB item, so use a small product catalog and keep the serialized summary below the DynamoDB item limit of 400 KB.

## AWS lab deployment
Check your account's credits, EC2 limits and regional prices first. The template requests one **t3.large** for short Hadoop lab sessions. Compute, its disk and the public IPv4 address can consume credits or incur charges. Use a billing alert and remove resources after the demo.

1. In CloudFormation, create a stack from cloud.yaml. Select a matching VPC and public subnet, your existing EC2 SSH key pair, and your own public IPv4 address followed by /32. Acknowledge IAM role creation. The stack creates a private S3 bucket, DynamoDB table, instance role, firewall and Amazon Linux EC2 instance. Get the instance address from Outputs.
2. From the folder containing RetailLedger, copy the project with `scp -i KEY.pem -r RetailLedger ec2-user@HOST:~/`. Replace KEY.pem and HOST with your key path and stack address.
3. Connect with `ssh -i KEY.pem -L 8080:127.0.0.1:8080 ec2-user@HOST`. Run the following in that session after cloud-init finishes:

~~~bash
cd ~/RetailLedger
bash setup.sh
source ~/retail-env.sh
python pipeline.py orders.csv --cloud
python app.py
~~~

4. Open http://127.0.0.1:8080 on your laptop. The SSH tunnel connects the browser to EC2. Keep the session open for the demo. Upload the modified sample and verify the new totals. In AWS show the original object under raw/ and the latest item in DynamoDB. To inspect HDFS while the job runs, open a second SSH session, source ~/retail-env.sh and run `hdfs dfs -ls -R /retail`. Working files are removed after the job. To see HDFS health run `hdfs dfsadmin -report`.
5. After a reboot, source ~/retail-env.sh, run `hdfs --daemon start namenode`, then `hdfs --daemon start datanode` and restart the app.
6. When the lab is finished, save any data you need, empty the project's S3 bucket and delete the CloudFormation stack. Confirm deletion completes.

The AWS account must permit CloudFormation, IAM roles, EC2, SSM public AMI lookup, S3 and DynamoDB. Neither AWS keys nor passwords belong in the source. The application is intended for one trusted operator through localhost or an SSH tunnel. Keep the application and Hadoop ports private.


## Demonstration and verification

Start with orders.csv (seven lines, six orders). Import annual-demo.csv for a full year of fictional sales from 720 orders. Use the dataset selector to switch back to the small ledger and explain why its order count differs from its row count. Order frequency means distinct orders placed in each calendar month.

Run `python verify.py` for a repeatable local check. It reconciles totals, product counts and monthly order frequency with SQL and exercises rejected uploads and saved reports. The HTTP API also provides /api/runs, /api/sales-by-region, /api/sales-by-category, /api/monthly-trends and /api/order-frequency. Add ?run= followed by a fingerprint from /api/runs to retrieve the corresponding dataset. Monetary values returned by the API are integer paise.

For the live lab, keep the EC2 application running, open a second SSH session, run `cd ~/RetailLedger`, `source ~/retail-env.sh` and `python verify_cloud.py`. The script checks the actual S3 source, recalculates its totals, compares the API and DynamoDB results and confirms HDFS has a live data node. Capture the output after a real deployment for your submission.
