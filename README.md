# AWS file catalog (S3 to Lambda to DynamoDB)

Drop a file into an S3 bucket and a Lambda function wakes up, pulls out the file's name, size and upload time, and saves it as a row in DynamoDB. Nothing is running in between.

I built this in an afternoon to actually use the event-driven pattern instead of just reading about it.

## How it fits together

S3 holds the files. Lambda runs the Python code. DynamoDB stores one record per file. IAM handles permissions, and CloudWatch is where the logs go.

When you upload something, S3 fires an object-created event and calls the function, handing it the details. The function reads what it needs from that event and writes a row to the table. It never opens the file itself. Start to finish it takes under a second.

## A few things I decided on purpose

**Two storage services instead of one.** S3 is cheap and holds anything, but it has no idea what's inside it. Asking which files are over 10 MB would mean listing and checking every object. DynamoDB answers that instantly but would be an expensive place to park actual files. So the files live in S3 and the facts about them live in DynamoDB. That split turns up everywhere once you start looking for it.

**The function doesn't read the file.** Everything I need is already in the event S3 sends, so there's no call to fetch the object and no permission granted for it. If I later need to open files, I'll add the permission then.

**A narrow IAM policy.** The role allows exactly one action, writing a single item, on exactly one table. Attaching the managed full-access policy for DynamoDB would have worked just as well and would also have given this function the ability to delete every table in my account.

**No credentials anywhere.** The function assumes an IAM role at runtime, so there are no access keys in this repo or in the function config.

I also loop over all the records in the event rather than just taking the first one, because S3 can send several files in a single event. Grabbing only the first works fine in testing and quietly loses files later. I also run the object key through URL decoding, since S3 encodes it and a file called "my photo.jpg" arrives as "my+photo.jpg".

## What went wrong

My first upload produced nothing. The table stayed empty.

Instead of going back through the settings I checked CloudWatch, and that answered half the question immediately. There was a log stream, so the function had definitely run and the trigger was fine. The error said it was a validation exception, and that one or more parameter values were invalid because the key "filename" was missing from the item.

Two useful things in that. First, it was a validation error and not an access denied error, which meant the request got to DynamoDB and was understood. My IAM role was already working, so there was no point looking there. Second, my table's partition key is "filename" and my code was writing "fileName". DynamoDB treats those as two different names.

I fixed the code rather than the table, because you can't rename a partition key after the table exists. Changing it would have meant deleting and rebuilding.

One more thing I hadn't expected. That single failed upload showed up three times in the logs. Lambda retries failed asynchronous invocations twice by default. Good to know before you write a function that does something you wouldn't want happening three times.

## Running it yourself

Everything is in us-east-2. All the pieces need to be in the same region or they can't see each other.

1. Make an S3 bucket.
2. Make a DynamoDB table with the partition key "filename" as a String, on-demand capacity.
3. Make an IAM role for Lambda with the basic execution role attached, plus the inline policy in the iam-policy.json file. Swap in your own account ID.
4. Make a Python Lambda function using that role, with the code from lambda_function.py.
5. Add an S3 trigger for all object-create events on the bucket.
6. Upload something and check the table.

## What this isn't

It's a learning project, tested with a handful of files. Things I know are wrong with it:

1. Using the filename as the partition key means two files with the same name overwrite each other. A unique ID would be the right key, with the filename as a normal attribute.
2. Deleting a file from S3 leaves a stale row behind, because I don't handle delete events.
3. There's no real error handling around the write. It just leans on Lambda's retries.
4. I clicked all of this together in the console, so there's no Terraform or CloudFormation.

Things I'd add next: file type and content type, handling delete events, a way to actually query the records, and defining the whole stack as code instead of clicking.
