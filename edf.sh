#!/bin/bash
kubectl delete jobs --all

submit() {   # name tenant runtime deadline
cat <<YAML | kubectl apply -f -
apiVersion: batch/v1
kind: Job
metadata:
  name: $1
  labels:
    tenant: $2
  annotations:
    deadline: "$4"
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: work
        image: busybox:1.36
        command: ["sleep", "$3"]
        resources:
          requests:
            cpu: 600m
            memory: 256Mi
YAML
}

submit b1 tenant-b 20 45
submit b2 tenant-b 20 45
submit b3 tenant-b 20 45

submit a1 tenant-a 60 200
submit a2 tenant-a 60 200
submit a3 tenant-a 60 200

kubectl wait --for=condition=complete job --all --timeout=600s

echo "JOB TENANT TOOK DEADLINE RESULT"
kubectl get jobs -o jsonpath='{range .items[*]}{.metadata.name} {.metadata.labels.tenant} {.metadata.annotations.deadline} {.metadata.creationTimestamp} {.status.completionTime}{"\n"}{end}' |
while read n t d s e; do
  took=$(( $(date -d "$e" +%s) - $(date -d "$s" +%s) ))
  if [ $took -le $d ]; then r=MET; else r=MISSED; fi
  echo "$n $t ${took}s ${d}s $r"
done
