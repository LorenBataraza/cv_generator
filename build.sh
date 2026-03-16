#!/bin/bash
PROFILE=${1:-hardware_engineer}
node merge.js profiles/$PROFILE.json > out/resume_$PROFILE.json
hackmyresume BUILD out/resume_$PROFILE.json TO out/$PROFILE.pdf -t modern
echo "✅ Generado: out/$PROFILE.pdf"
