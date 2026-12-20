# Read window

A file read starts at offset and wants count bytes. Return the largest number available, limited by count. Handle a request at EOF and a request whose mathematical end would exceed u32.
