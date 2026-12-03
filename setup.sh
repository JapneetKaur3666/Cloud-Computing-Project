#!/usr/bin/env bash
# Run as ec2-user on a fresh Amazon Linux 2023 host.
set -euo pipefail
sudo dnf install -y java-11-amazon-corretto-headless python3-pip tar gzip
python3 -m venv ~/retail-env
~/retail-env/bin/pip install boto3
version=3.4.1
cd "$HOME"
base="https://archive.apache.org/dist/hadoop/common/hadoop-$version"
curl -fLO "$base/hadoop-$version.tar.gz"
curl -fLO "$base/hadoop-$version.tar.gz.sha512"
digest=$(grep -Eo '[0-9A-Fa-f]{128}' "hadoop-$version.tar.gz.sha512" | head -1)
echo "$digest  hadoop-$version.tar.gz" | sha512sum -c -
tar xzf "hadoop-$version.tar.gz"
export HADOOP_HOME="$HOME/hadoop-$version"
export JAVA_HOME=$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")
test -x "$JAVA_HOME/bin/java"
echo "export JAVA_HOME=$JAVA_HOME" >> "$HADOOP_HOME/etc/hadoop/hadoop-env.sh"
cat > ~/retail-env.sh <<EOF
source /etc/profile.d/retail.sh
export JAVA_HOME=$JAVA_HOME HADOOP_HOME=$HADOOP_HOME
export PATH=$HOME/retail-env/bin:$HADOOP_HOME/bin:\$PATH
export STREAMING_JAR=$HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-$version.jar
EOF
source ~/retail-env.sh
conf="$HADOOP_HOME/etc/hadoop"
cat > "$conf/core-site.xml" <<EOF
<configuration><property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property><property><name>hadoop.tmp.dir</name><value>$HOME/retail-hdfs</value></property></configuration>
EOF
echo '<configuration><property><name>dfs.replication</name><value>1</value></property></configuration>' > "$conf/hdfs-site.xml"
# HDFS daemons run separately; MapReduce uses the single-host LocalJobRunner.
if [ ! -f "$HOME/retail-hdfs/dfs/name/current/VERSION" ]; then hdfs namenode -format -nonInteractive; fi
hdfs --daemon start namenode
hdfs --daemon start datanode
hdfs dfsadmin -safemode wait
hdfs dfs -mkdir -p /retail
