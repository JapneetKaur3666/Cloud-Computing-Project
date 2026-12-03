# Retail Ledger
## UCS531 project report: Cloud-Based E-Commerce Analytics

### Business problem
A retailer receives order exports containing one row per product purchased. The owner wants to compare regions, identify products to restock and see whether a strong month reflects more orders or larger purchases. Counting CSV rows would overstate orders whenever a customer buys multiple products. Retail Ledger preserves the original export and calculates both revenue and distinct orders.

### Design and data flow
The operator uploads an INR sales CSV through the dashboard. In cloud mode the EC2 application identifies the file by its SHA-256 fingerprint and uploads the original bytes to private S3 storage. It reads the object, validates and normalizes the rows, and writes the batch to HDFS. Hadoop Streaming runs the mapper and reducer. After the job finishes, the application commits the completed report and latest-report pointer as two records in one DynamoDB transaction. The REST service can now serve a dashboard even after the temporary Hadoop job directory is removed.

| UCS531 topic | Where to see it |
|---|---|
| Cloud architecture, IaaS and virtualization | CloudFormation describes an EC2 virtual machine, network access and identity. |
| Object storage and shared access | S3 retains the source object independently of the EC2 filesystem. |
| HDFS and MapReduce | The job input and output use HDFS. Python mapper and reducer programs use Hadoop Streaming. |
| NoSQL and RESTful services | DynamoDB stores report documents by fingerprint. An HTTP GET retrieves a result without running another batch. |
| SQL | The verification suite independently groups the sample in SQLite and checks the results against the pipeline. |
| Security and cost management | A restricted instance role accesses the named bucket and table. The lab uses SSH tunnelling and has a cleanup procedure. |

### Calculations
Revenue equals quantity multiplied by unit price. Internally prices use integer paise. Each sales line emits revenue for its month, region and category, units for its product, and an order key containing month and order ID. The reducer sums monetary and unit values and counts each distinct order key once. The monthly order frequency is the number of distinct orders in each month. Average order value equals total revenue divided by the order count. The dashboard ranks products by units, not by revenue.

### Reproducible results
The small fictional dataset has seven rows and six orders. January contributes INR 1,250, February INR 1,350 and March INR 900. Each month has two orders. Total revenue is INR 3,500 and average order value is INR 583.33. Changing the first notebook quantity from two to three raises revenue to INR 3,650 with the same six orders. The second fictional dataset covers twelve months and contains 720 orders totalling INR 1,381,342.

### Presentation sequence
1. Open the six-order report and trace order A01 through its two lines.
2. Import annual-demo.csv. Select a month in the source file and compare its chart totals with the order-frequency panel. Switch the dataset selector back to the first report.
3. In the deployed AWS lab, show the private S3 object, run the cloud verification script, and open the monthly-trends REST response. Use the deployment guide to reproduce the demonstration.
4. Explain the deployment boundary: the single EC2 machine has one HDFS data node and runs Hadoop jobs locally. Demonstrating inter-machine replication or fault tolerance would require multiple data nodes.

### Evidence and limits
The application passed local HTTP upload and retrieval checks. The test suite reconciled the sample with SQL, retained the previous report after an invalid file and retrieved older datasets by fingerprint. The local execution path uses Python sorting and JSON files. On December 3 the hosted EC2 dashboard accepted the sample CSV in Sydney. Single-node HDFS and Hadoop processed the upload and the report was published to DynamoDB. The compute stack uses m7i-flex.large and reuses the existing storage stack. The example data are synthetic; the same importer accepts real exports conforming to the schema in README.md. This release supports one trusted operator and fulfilled sales in a single currency.
