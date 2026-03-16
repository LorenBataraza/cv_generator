#!/bin/bash
PROFILE=${1}
TEMPLATE=${2}
cat profiles/$PROFILE.json > out/resume_$PROFILE.json
hackmyresume BUILD out/resume_$PROFILE.json TO out/$PROFILE.pdf -t ~/.nvm/versions/node/v16.20.2/lib/node_modules/jsonresume-theme-$TEMPLATE
echo "✅ Generado: out/$PROFILE.pdf"

