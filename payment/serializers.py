from rest_framework import serializers
from rest_framework import serializers
from .models import SubscriptionPlan, Description
from authentications.serializers import CustomUserSerializer
from .models import Subscription


class SubscriptionSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer(read_only=True)

    class Meta:
        model = Subscription
        fields = '__all__'


class DescriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Description
        fields = ['id', 'text', 'created_at']

class SubscriptionPlanSerializer(serializers.ModelSerializer):
    descriptions = DescriptionSerializer(many=True, read_only=True)

    class Meta:
        model = SubscriptionPlan
        fields = ['id', 'name', 'price', 'duration_type', 'descriptions', 'created_at', 'updated_at']



class CreateAndUpdatePlan(serializers.ModelSerializer):
    description = DescriptionSerializer(many=True, required=False)
    class Meta:
        model = SubscriptionPlan
        fields = ['id','name', 'duration_type', 'price', 'description']
        read_only_fields = ['id']

    def create(self, validated_data):
        description_data = validated_data.pop('description', [])
        plan = SubscriptionPlan.objects.create(**validated_data)
        for desc in description_data:
            Description.objects.create(plan=plan, **desc)
        return plan
    
    def update(self, instance, validated_data):
        description_data = validated_data.pop('description', [])
        instance.name = validated_data.get('name', instance.name)
        instance.duration_type = validated_data.get('duration_type', instance.duration_type)
        instance.price = validated_data.get('price', instance.price)
        instance.save()

        if description_data:
            instance.descriptions.all().delete()
            for desc in description_data:
                Description.objects.create(plan=instance, **desc)
        return instance